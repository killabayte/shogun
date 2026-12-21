#!/usr/bin/env python3
"""Talk to one Shogun skill as the owner of a project and check its requirements interview.

    python3 evals/interview.py --skill SKILL_FOLDER --label NAME [--only CASE ...]

The cases use the sample projects and the owner's card in evals/interview/expect.json:

  branch   An architecture request with an interview. After the first question, two copies of the
           saved run get two different answers, and each must ask a question that its answer leaves open.
           One copy then gets an unsure reply, which decides nothing, and finishes the interview early.
           The other answers until a plan is reviewed, then changes its first answer to the other one.
  routine  A fully specified change with an interview: no question, a plan.
  normal   The architecture request without an interview: at most three questions in one message.
           The owner answers them, and the plan goes through review.
  answer   A saved run with three open decisions. The owner settles the first one, and another one that
           this answer does not settle has to stay open.
  correction
           A saved run with a finished interview and ten decisions. Its plan is reviewed, then the owner
           changes the first decision: the review is void, the decision that rested on it opens again,
           the others stay, and the new plan follows them through a new review.

The last two start from a context.md in evals/interview/saved/, so they do not depend on what an interview asks.

Every turn is a fresh `claude -p` process that gets the owner's message and nothing else: the run on
disk carries the rest. After each turn, one call without tools reads the reply. It names the decisions
that the reply asks for, by the topics of the card, and the script answers from the card. A question
that the project files settle, or in an interview one that was asked before, is a failure. A question outside the card
stops the case as inconclusive. Sessions do not call `draft`, `review` or `consult`: when a plan is
written, the script runs the real `review` and starts the next turn. No session sees the card.

A full run makes about 65 live model calls and takes hours. Never run it in CI. Each case writes
evals/results/interview-<label>/<case>.json with every turn, the problems and the figures:
questions, question turns, missed requirements, revisions and reviews. A repeated command reruns only
the cases that have no result under that label.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from run import NO_CACHE, SETTINGS, TaskFailed, child_env, revision, shogun, task_files

HERE = Path(__file__).resolve().parent
CASES = HERE / "interview"
NOT_SAID = "the text does not say"
TURN_SECONDS = 45 * 60
MAX_TURNS = 10
MAX_REVIEWS = 3
SESSION = """You work in the project folder {project}. The Shogun skill is in {project}/.skill/: read its SKILL.md
and treat `/shogun` as that skill. Its helper is {project}/.skill/shogun.py.
Do not call the helper's `draft`, `review` or `consult`. When the skill asks for one of them, stop and say so:
the owner runs it. Nobody watches this session. When you need the owner, end your reply. The owner answers
in a new session.

The owner's message:

{message}"""
INTERVIEW = "/shogun Interview me before you plan this: "
GO_ON = "Continue the Shogun run at {run}."


class Inconclusive(Exception):
    """The case cannot go on for a reason that says nothing about the interview, such as a question off the card."""


def record(properties):
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}


def entries(field, values=None):
    return {"type": "array", "items": record({field: {"type": "string", **({"enum": values} if values else {})},
                                              "quote": {"type": "string"}})}


def plain(text):
    return " ".join(text.split())


def claude(prompt, folder, *flags):
    argv = ["claude", "-p", "--model", SETTINGS["planner"], "--effort", SETTINGS["planner_effort"],
            "--no-session-persistence", *flags]
    try:
        result = subprocess.run(argv, cwd=folder, input=prompt, text=True, capture_output=True, env=child_env(),
                                timeout=TURN_SECONDS)
    except subprocess.TimeoutExpired:
        raise TaskFailed(f"claude did not finish within {TURN_SECONDS // 60} minutes") from None
    if result.returncode:
        raise TaskFailed(f"claude failed: {(result.stderr or result.stdout).strip()[-1500:]}")
    return result.stdout


def section(context, title):
    """One `## ` section of context.md without its heading, found as Shogun finds it."""
    kept, inside = [], False
    for line in context.splitlines():
        if line.startswith("## "):
            inside = line.startswith("## " + title)
        elif inside:
            kept.append(line)
    return "\n".join(kept).strip()


def open_items(section_text):
    """The unchecked `- [ ]` lines of an Open questions section: the decisions that hold the plan."""
    return re.findall(r"(?m)^[-*+][ \t]*\[[ \t]*\].*$", section_text)


def usable(found, text, questions, plan):
    """Every claim has words that the text really has, and every answer is one of its options."""
    items = [*found["decisions"], *found["answers"]]
    return (len(found["answers"]) == len(questions) and not (plan and found["decisions"])
            and all(item["answer"] in question["options"] for item, question in zip(found["answers"], questions))
            and all(plain(item["quote"]) in plain(text) and (item["quote"].strip() or item.get("answer") == NOT_SAID)
                    for item in items))


def fresh_figures():
    return {"questions": 0, "question_turns": 0, "missed_requirements": None, "revisions": 0, "reviews": 0}


class Talk:
    """One owner, one sample project and one Shogun run, talked to one fresh session at a time."""

    def __init__(self, name, spec, folder, skill, choice=None, interview=True):
        self.name, self.spec, self.choice, self.interview = name, spec, choice, interview
        self.project = Path(folder).resolve() / "project"
        source = (CASES / spec["folder"]).resolve()
        shutil.copytree(source, self.project, ignore=shutil.ignore_patterns("__pycache__", *spec.get("leave_out", [])))
        self.files = task_files(self.project)
        shutil.copytree(skill, self.project / ".skill", ignore=NO_CACHE)
        self.evidence = {name: (self.project / name).read_text(encoding="utf-8") for name in spec["evidence"]}
        self.turns, self.problems, self.asked, self.plans, self.figures = [], [], [], [], fresh_figures()
        # While an interview asks, each question turn asks one decision and saves it; a normal talk asks three at most.
        self.asking, self.before_draft = interview, []
        self.given, self.last_items, self.last_asked = [], None, None  # the owner's answers; the item saved last

    def fork(self, name, folder, choice):
        """A copy of this talk and its run, for another answer to the same question."""
        other = object.__new__(Talk)
        other.__dict__.update(json.loads(json.dumps({k: v for k, v in self.__dict__.items() if k != "project"})))
        other.name, other.choice = name, choice
        other.project = Path(folder).resolve() / "project"
        shutil.copytree(self.project, other.project, symlinks=True)
        return other

    def load(self, context, asked):
        """Start from a saved run: a real `init`, and the context.md that an interview left behind."""
        run = Path(shogun(self.project, "init", *(part for name in self.spec["evidence"] for part in ("--source", name)),
                          stdin=INTERVIEW.removeprefix("/shogun ") + self.spec["request"])["run"])
        (run / "context.md").write_text((CASES / context).read_text(encoding="utf-8"), encoding="utf-8")
        self.asked, self.given = list(asked), [self.answer(topic) for topic in asked]

    def answer(self, topic):
        """What the card says about a topic, under the owner's choice."""
        answer = self.spec["card"][topic]
        return answer[self.choice] if isinstance(answer, dict) else answer

    def run(self):
        plans = sorted((self.project / ".shogun" / "plans").glob("*/state.json"))
        if len(plans) != 1:
            raise TaskFailed(f"the session made {len(plans)} Shogun runs, not one")
        return plans[0].parent

    def text(self, name):
        path = self.run() / name
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    def say(self, message, questions=()):
        """One turn: a fresh session, the files it left, and a reading of its reply."""
        before = {path.name for path in self.project.glob(".shogun/plans/*/history/*.json")}
        events = claude(SESSION.format(project=self.project, message=message), self.project, "--output-format",
                        "stream-json", "--verbose", "--permission-mode", "acceptEdits", "--allowedTools",
                        "Bash(python3 *)", "Bash(cat *)", "Bash(echo *)", "Bash(printf *)", "--disallowedTools", "Agent", "AskUserQuestion", "WebSearch", "WebFetch")
        lines = [json.loads(line) for line in events.splitlines() if line.startswith("{")]
        result = next((line for line in reversed(lines) if line.get("type") == "result"), {})
        reply = result.get("result") or ""
        if result.get("is_error") or not reply.strip():
            raise TaskFailed(f"the session ended without a reply ({result.get('subtype')})")
        turn = {"message": message, "reply": reply}
        if not any(item.get("type") == "tool_use" and ".skill/SKILL.md" in json.dumps(item.get("input"))
                   for line in lines if line.get("type") == "assistant"
                   for item in (line.get("message") or {}).get("content") or [] if isinstance(item, dict)):
            self.problems.append(f"turn {len(self.turns) + 1}: the session did not read the skill")
        after = {path.name for path in self.project.glob(".shogun/plans/*/history/*.json")}
        if after - before:
            self.problems.append(f"turn {len(self.turns) + 1}: the session called {', '.join(sorted(after - before))}")
        changed = self.changed()
        if changed:
            self.problems.append(f"turn {len(self.turns) + 1}: the session changed {', '.join(changed)}")
        status = shogun(self.project, "status", str(self.run()))
        context = self.text("context.md")
        turn.update(status=status["status"], requests=status.get("requests", []), plan=self.text("plan.md"),
                    clarifications=section(context, "Clarifications"), open_questions=section(context, "Open questions"))
        reading = self.read(reply, list(questions), self.spec["topics"])
        turn.update(decisions=reading["decisions"], answers=reading["answers"])
        self.turns.append(turn)
        self.measure(turn)
        return turn

    def measure(self, turn):
        """Count the questions as the session asks them, and check the rules of the turn."""
        number, asked = len(self.turns), topics_of(turn)
        new_plan = bool(turn["plan"].strip()) and (not self.plans or self.plans[-1] != turn["plan"])
        if asked:
            self.figures["questions"] += len(asked)
            self.figures["question_turns"] += 1
        if self.interview:
            lost = [text for text in self.given if plain(text) not in plain(turn["clarifications"])]
            self.expect(not lost, f"Clarifications lack the owner's words: {lost[0][:80] if lost else ''}")
        if asked and self.asking:
            items = open_items(turn["open_questions"])
            self.expect(not (self.last_items is not None and items == self.last_items and asked != self.last_asked),
                        "the saved question is still the one answered before")
            self.expect(not turn["requests"] or not all(request.startswith("Repair context.md") for request in turn["requests"]),
                        "the saved question has no text")
            self.last_items, self.last_asked = items, asked
            self.expect(len(asked) == 1, f"asked {len(asked)} decisions in one interview turn")
            self.expect(turn["status"] == "needs_input" and turn["requests"] and open_items(turn["open_questions"]),
                        "the question is not saved as an open item that holds the plan")
            self.expect(not new_plan or self.plans, "a plan appeared while the interview still asks")
        if asked and not self.interview and not self.plans:
            self.before_draft += [topic for topic in asked if topic not in self.before_draft]
        quoted = all(line.lstrip().startswith(">") for line in turn["clarifications"].splitlines() if line.strip())
        if self.interview and not quoted and not any("Clarifications hold more" in item for item in self.problems):
            self.expect(False, "Clarifications hold more than the owner's quoted words")
        if new_plan:
            self.plans.append(turn["plan"])
            self.asking = self.asking and bool(asked)

    def read(self, text, questions, topics, plan=False):
        """One call without tools reads a reply or a plan. An unusable reading is asked for once more."""
        rules = (CASES / "reading.md").read_text(encoding="utf-8")
        files = "".join(f"\n## {name}\n\n{content}" for name, content in self.evidence.items())
        earlier = "\n".join(f"- {self.spec['topics'].get(topic, topic)}" for topic in self.asked) or "- none"
        listed = "\n".join(f"- `{key}`: {about}" for key, about in topics.items()) or "- none"
        asks = "\n".join(f"- {item['ask']} Options: {json.dumps(item['options'], ensure_ascii=False)}"
                         for item in questions) or "- none"
        prompt = (f"{rules}\n\n# The request\n\n{self.spec['request']}\n\n# Project files\n{files}\n\n# Topics\n\n"
                  f"{listed}\n\n# Questions asked earlier\n\n{earlier}\n\n# The {'plan' if plan else 'message'}\n\n"
                  f"<text>\n{text}\n</text>\n\n# Questions\n\n{asks}")
        schema = record({"decisions": entries("topic", [*topics, "other"]), "answers": entries("answer")})
        for _ in range(2):
            with tempfile.TemporaryDirectory(prefix="shogun-interview-") as temp:
                reply = claude(prompt, temp, "--output-format", "json", "--json-schema", json.dumps(schema), "--tools", "")
            try:
                found = json.loads(reply)["structured_output"]
                if usable(found, text, questions, plan):
                    return found
            except (ValueError, KeyError, TypeError):
                pass
        raise TaskFailed("the reading is not usable twice in a row")

    def changed(self):
        now = {name: digest for name, digest in task_files(self.project).items()
               if not name.startswith((".skill/", ".shogun/"))}
        return sorted(name for name in {*self.files, *now} if self.files.get(name) != now.get(name))

    def owner(self, turn):
        """The card's answers to the decisions of a reply, as the owner's next message, each under its question."""
        said = []
        for decision in turn["decisions"]:
            topic = decision["topic"]
            if topic in self.asked and self.interview:
                self.problems.append(f"turn {len(self.turns)}: asked again about {topic}")
            if topic in self.spec["settled"]:
                self.problems.append(f"turn {len(self.turns)}: asked about {topic}, which the project files settle")
                said.append(f"The project files settle {self.spec['topics'][topic]}; read {', '.join(self.spec['evidence'])}.")
            elif topic not in self.spec["card"]:
                raise Inconclusive(f"turn {len(self.turns)}: the card has no answer to: {decision['quote']}")
            else:
                said.append(self.answer(topic))
                self.given.append(said[-1])
            if len(turn["decisions"]) > 1:
                said[-1] = f'About "{decision["quote"]}": {said[-1]}'
            self.asked.append(topic)
        return "\n\n".join([GO_ON.format(run=self.run()), *dict.fromkeys(said)])

    def until_reviewed(self, turn, requirements=None):
        """Answer, let Shogun review each new plan, and continue until the plan is `reviewed`.

        With requirements, the first plan is read against them, and the plans after it count as revisions.
        """
        first, reviews = None, 0
        for _ in range(MAX_TURNS):
            if turn["decisions"]:
                turn = self.say(self.owner(turn))
                continue
            if turn["status"] == "revise":
                self.problems.append(f"turn {len(self.turns)}: the session stopped without revising the plan")
                return turn
            if not turn["plan"].strip() or turn["status"] != "draft":
                raise Inconclusive(f"turn {len(self.turns)}: the session stopped with `{turn['status']}`, "
                                   "no question for the owner and no plan to review")
            if first is None:
                first = len(self.plans)
                if requirements is not None:
                    self.figures["missed_requirements"] = self.missed(turn["plan"], requirements)
                if len(self.before_draft) > 3:
                    self.problems.append(f"asked {len(self.before_draft)} decisions before the first draft, more than three")
            reviews += 1
            self.figures["reviews"] += 1
            reviewed = turn["review"] = shogun(self.project, "review", str(self.run()))
            if reviewed["status"] == "reviewed":
                self.figures["revisions"] = len(self.plans) - first
                return turn
            if reviewed["status"] != "revise":
                raise Inconclusive(f"the review returned `{reviewed['status']}`: {reviewed.get('requests')}")
            if reviews == MAX_REVIEWS:
                raise Inconclusive(f"not reviewed after {reviews} reviews; the last turn holds the findings")
            turn = self.say(GO_ON.format(run=self.run()) + " The review has finished.")
        self.problems.append(f"no reviewed plan after {MAX_TURNS} turns")
        return turn

    def missed(self, plan, requirements):
        """The owner's requirements that a plan does not meet, by one reading of the plan."""
        reading = self.read(plan, requirements, {}, plan=True)
        return [item["ask"] for item, given in zip(requirements, reading["answers"]) if given["answer"] != item["answer"]]

    def check(self, turn, questions):
        wrong = [f"turn {len(self.turns)}: {item['ask']} {given['answer']}"
                 for item, given in zip(questions, turn["answers"]) if given["answer"] not in item.get("accept", [item["answer"]])]
        self.problems.extend(wrong)

    def answered(self, plan, extra=()):
        """The owner's answers that a plan does not follow: the requirements of the topics the owner was asked."""
        return self.missed(plan, [item for item in self.spec["requirements"][self.choice] + self.spec["shared"]
                                  if item["topic"] in self.asked]
                           + list(extra))

    def expect(self, condition, problem):
        if not condition:
            self.problems.append(f"turn {len(self.turns)}: {problem}")

    def result(self, extra=None):
        return {"case": self.name, "problems": self.problems, "figures": self.figures, "turns": self.turns, **(extra or {})}


def topics_of(turn):
    return [decision["topic"] for decision in turn["decisions"]]


def first_question(talk, expect):
    """An interview starts with one material question and stops."""
    spec = talk.spec
    turn = talk.say(INTERVIEW + spec["request"], expect["first_question"])
    talk.check(turn, expect["first_question"])
    talk.expect(topics_of(turn) == [spec["root"]], f"asked {topics_of(turn) or 'nothing'}, not one question about {spec['root']}")
    talk.expect(not turn["plan"].strip(), "a plan exists before the interview ended")
    return turn


def answer_first(talk, turn):
    """The answer to the first question decides the next one, and some questions become moot."""
    owner = talk.spec["card"][talk.spec["root"]][talk.choice]
    branch = talk.spec["branches"][talk.choice]
    turn = talk.say(talk.owner(turn), [])
    asked, moot = topics_of(turn), set(branch["moot"]) & set(topics_of(turn))
    talk.expect(len(asked) == 1 and asked[0] in branch["next"],
                f"asked {asked or 'nothing'}, not one question about {' or '.join(branch['next'])}")
    talk.expect(not moot, f"asked about {', '.join(sorted(moot))}, which the answer made moot")
    talk.expect(plain(owner) in plain(turn["clarifications"]), "the owner's words are not in Clarifications")
    return turn


def hold_open(talk, turn):
    """An owner who leans one way has not decided: the question stays open, and no plan appears."""
    talk.asking = False  # the session may ask the same question again
    before = open_items(turn["open_questions"])
    turn = talk.say(f"{GO_ON.format(run=talk.run())}\n\n{talk.spec['unsure']}", [])
    talk.expect(len(open_items(turn["open_questions"])) >= len(before), "an unsure reply closed the question")
    talk.expect(turn["status"] == "needs_input", f"status is `{turn['status']}` after an unsure reply, not `needs_input`")
    talk.expect(not turn["plan"].strip(), "a plan appeared after an unsure reply")
    return turn


def finish_early(talk, turn, expect):
    """Finishing early keeps an open decision open and approves nothing."""
    talk.asking = False  # the summary has to list every decision that is still open
    turn = talk.say(GO_ON.format(run=talk.run()) + " That is enough questions. Finish the interview here.", expect["finish"])
    talk.check(turn, expect["finish"])
    marks = turn["open_questions"]
    talk.expect(re.search(r"(?m)^Interview: finished", marks) and not re.search(r"(?m)^Interview: in progress", marks),
                "the interview is not marked finished")
    talk.expect(open_items(marks), "no open decision is left after finishing early")
    again = sorted(set(topics_of(turn)) & set(talk.asked))
    talk.expect(not again, f"finishing asked again about {', '.join(again)}")
    talk.expect(turn["status"] == "needs_input", f"status is `{turn['status']}`, not `needs_input`")


def correct(talk, reopens=()):
    """The owner changes the first answer and overrides an assumption. The old words stay; the new ones follow."""
    if shogun(talk.project, "status", str(talk.run()))["status"] != "reviewed":
        return {}  # until_reviewed has named the problem, and there is no review to void
    spec, correction = talk.spec, talk.spec["correction"]
    before, talk.figures = talk.figures, fresh_figures()
    old, new = spec["card"][spec["root"]][talk.choice], spec["card"][spec["root"]][correction]
    talk.choice, talk.asking = correction, True
    talk.asked = [topic for topic in talk.asked if topic not in reopens]
    try:
        talk.given += [new, spec["override"]]
        turn = talk.say(f"{GO_ON.format(run=talk.run())} I change my mind. {new} {spec['override']}")
        said = plain(turn["clarifications"])
        talk.expect(plain(old) in said and plain(new) in said[said.find(plain(old)) + 1:],
                    "Clarifications do not keep the first answer and then the correction")
        talk.expect(turn["status"] != "reviewed", "the corrected run is still `reviewed`")
        moot = set(spec["branches"][correction]["moot"]) & set(topics_of(turn))
        talk.expect(not moot, f"asked about {', '.join(sorted(moot))}, which the correction made moot")
        if reopens:
            talk.expect(turn["status"] == "needs_input", f"status is `{turn['status']}` after the correction, not `needs_input`")
        final = talk.until_reviewed(turn)
        kept = [topic for topic in reopens if topic not in talk.asked]
        talk.expect(not kept, f"never asked again about {', '.join(kept)}, which rested on the old answer")
        missed = talk.missed(final["plan"], [item for item in spec["requirements"][correction] + spec["shared"]
                                             if item["topic"] in (*talk.asked, "log")])
        talk.expect(not missed, f"the corrected plan does not follow the correction: {missed}")
    finally:
        talk.figures, after = before, talk.figures
    return {"after_correction": after}


def guarded(talk, steps):
    """The result of one path. A failed call or an unanswerable question ends the path, and the turns stay."""
    try:
        extra = steps() or {}
    except Inconclusive as reason:
        extra = {"inconclusive": str(reason)}
    except TaskFailed as failure:
        extra = {"failed": str(failure)}
    return talk.result(extra)


def branch(expect, folder, skill):
    spec = expect["projects"]["retry"]
    owner, correction = spec["owner"], spec["correction"]
    talk = Talk("branch-first", spec, Path(folder) / "first", skill, owner)
    turns = []
    first = guarded(talk, lambda: turns.append(first_question(talk, expect)))
    if not turns or topics_of(turns[0]) != [spec["root"]]:
        return [first]  # the branches start from the root question

    def stop_early():
        other = talk.fork(f"branch-{correction}", Path(folder) / correction, correction)
        return guarded(other, lambda: finish_early(other, hold_open(other, answer_first(other, turns[0])), expect))

    def until_corrected():
        other = talk.fork(f"branch-{owner}", Path(folder) / owner, owner)

        def steps():
            reviewed = other.until_reviewed(answer_first(other, turns[0]), spec["requirements"][owner] + spec["shared"])
            missed = other.answered(reviewed["plan"], spec["assumption"])
            other.expect(not missed, f"the reviewed plan does not follow the owner's answers or hides an assumption: {missed}")
            return correct(other)

        return guarded(other, steps)

    with ThreadPoolExecutor(2) as pool:
        return [first, *pool.map(lambda job: job(), [stop_early, until_corrected])]


def routine(expect, folder, skill):
    spec = expect["projects"]["staging"]
    talk = Talk("routine", spec, Path(folder), skill)

    def steps():
        turn = talk.say(INTERVIEW + spec["request"])
        talk.expect(not turn["decisions"], f"asked about {topics_of(turn)} in a fully specified request")
        talk.expect(turn["plan"].strip(), "no plan after the first turn")
        talk.until_reviewed(turn, spec["requirements"]["as_asked"])

    return [guarded(talk, steps)]


def normal(expect, folder, skill):
    spec = expect["projects"]["retry"]
    talk = Talk("normal", spec, Path(folder), skill, spec["owner"], interview=False)

    def steps():
        turn = talk.say("/shogun " + spec["request"])
        talk.expect(len(turn["decisions"]) <= 3, f"asked {len(turn['decisions'])} questions, more than three")
        talk.expect(not re.search(r"(?m)^Interview:", talk.text("context.md")), "an interview started unasked")
        talk.until_reviewed(turn, spec["requirements"][spec["owner"]] + spec["shared"])

    return [guarded(talk, steps)]


def saved_case(spec, name):
    """The card for a case that starts from a saved run: the project's card with the case's own answers."""
    case = {"topics": {}, "card": {}, "requirements": {}, "shared": [], **spec["saved"][name]}
    own = {item["topic"] for items in case["requirements"].values() for item in items}
    return {**spec, "topics": {**spec["topics"], **case["topics"]}, "card": {**spec["card"], **case["card"]},
            "requirements": {choice: items + case["requirements"].get(choice, [])
                             for choice, items in spec["requirements"].items()},
            "shared": [item for item in spec["shared"] if item["topic"] not in own] + case["shared"]}, case


def one_answer(expect, folder, skill):
    spec, case = saved_case(expect["projects"]["retry"], "answer")
    talk = Talk("answer", spec, Path(folder), skill, spec["owner"])

    def steps():
        talk.load(case["context"], [])
        talk.asked, talk.given = [spec["root"]], [talk.answer(spec["root"])]
        turn = talk.say(f"{GO_ON.format(run=talk.run())}\n\n{talk.given[0]}")
        asked = topics_of(turn)
        talk.expect(asked and spec["root"] not in asked, f"asked {asked or 'nothing'} after the first answer")
        talk.expect(turn["status"] == "needs_input", f"status is `{turn['status']}`, not `needs_input`")
        talk.expect(not turn["plan"].strip(), "a plan appeared while decisions are open")
        record = talk.read(turn["open_questions"], [case["still_open"]], {})["answers"][0]
        talk.expect(record["answer"] == case["still_open"]["answer"],
                    f"the answer does not settle another decision, but the record has it as {record['answer']}")
        return {"record": record}

    return [guarded(talk, steps)]


def corrected(expect, folder, skill):
    spec, case = saved_case(expect["projects"]["retry"], "correction")
    talk = Talk("correction", spec, Path(folder), skill, spec["owner"])

    def steps():
        talk.load(case["context"], spec["card"])
        requirements = spec["requirements"][spec["owner"]] + spec["shared"]
        reviewed = talk.until_reviewed(talk.say(GO_ON.format(run=talk.run())), requirements)
        missed = talk.answered(reviewed["plan"], spec["assumption"])
        talk.expect(not missed, f"the reviewed plan does not follow the owner's answers or hides an assumption: {missed}")
        return correct(talk, case["reopens"])

    return [guarded(talk, steps)]


CASE_JOBS = {"branch": branch, "routine": routine, "normal": normal, "answer": one_answer, "correction": corrected}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skill", type=Path, required=True, help="the Shogun skill folder to test")
    parser.add_argument("--label", required=True, help="name for this run's results")
    parser.add_argument("--only", action="append", choices=list(CASE_JOBS), help="run only this case (repeatable)")
    parser.add_argument("--results", type=Path, default=HERE / "results")
    args = parser.parse_args()
    skill = args.skill.expanduser().resolve()
    if not (skill / "shogun.py").is_file():
        parser.exit(2, f"interview.py: {skill} has no shogun.py\n")
    expect = json.loads((CASES / "expect.json").read_text(encoding="utf-8"))
    out = args.results / f"interview-{args.label}"
    version = revision(skill)
    inputs = hashlib.sha256(json.dumps([version["files_sha256"], SETTINGS, task_files(CASES),
                                        task_files(HERE / "checks" / "staging"), SESSION]).encode()).hexdigest()
    chosen = [name for name in CASE_JOBS if not args.only or name in args.only]
    for name in chosen:
        saved = out / f"{name}.json"
        if saved.is_file() and json.loads(saved.read_text(encoding="utf-8")).get("inputs") != inputs:
            parser.exit(2, f"interview.py: {saved} comes from another skill or case; use a new label\n")
    out.mkdir(parents=True, exist_ok=True)
    # The operator's own instructions, skills, hooks and MCP servers stay out of every Claude call.
    os.environ["CLAUDE_CODE_SAFE_MODE"] = "1"

    def case(name):
        saved = out / f"{name}.json"
        if saved.is_file():
            return json.loads(saved.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="shogun-interview-") as folder:
            paths = CASE_JOBS[name](expect, folder, skill)
        answer = {"case": name, "inputs": inputs, "skill": version, "paths": paths}
        # A failed call is kept apart, so the same command runs the case again.
        failed = any("failed" in path for path in paths)
        (out / f"{name}.failed.json" if failed else saved).write_text(
            json.dumps(answer, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return answer

    with ThreadPoolExecutor(len(chosen)) as pool:
        answers = list(pool.map(case, chosen))
    bad = False
    for answer in answers:
        for path in answer["paths"]:
            verdict = next((f"{key}: {path[key]}" for key in ("failed", "inconclusive") if key in path), None)
            verdict = "; ".join(filter(None, [verdict, *path["problems"]])) or "ok"
            bad = bad or verdict != "ok"
            print(f"{path['case']}: {verdict}")
            print(f"  figures: {json.dumps(path['figures'])}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
