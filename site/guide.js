"use strict";

const articles = [...document.querySelectorAll("article[data-scenario]")];
const caseButtons = [...document.querySelectorAll("[data-case]")];
const stageBar = document.querySelector("#stages");
const back = document.querySelector("#back");
const forward = document.querySelector("#forward");
const requests = {
  compatibility: "“Rename the export field and keep existing clients working.”",
  evidence: "“Plan when we can stop providing export v1. Use our customer support contract.”"
};
let scenario;
let step;

function showStep(index) {
  const frames = [...scenario.querySelectorAll(".frame")];
  step = index;
  frames.forEach((frame, position) => {
    frame.hidden = position !== step;
    stageBar.children[position].setAttribute("aria-pressed", String(position === step));
  });
  document.querySelector("#counter").textContent = `Stage ${step + 1} of ${frames.length} · ${frames[step].dataset.stage}`;
  back.disabled = step === 0;
  forward.textContent = step === frames.length - 1 ? "Restart example" : "Next stage";
}

function selectCase(name) {
  scenario = articles.find(article => article.dataset.scenario === name);
  articles.forEach(article => { article.hidden = article !== scenario; });
  caseButtons.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.case === name)));
  document.querySelector("#request").textContent = requests[name];
  stageBar.replaceChildren();
  scenario.querySelectorAll(".frame").forEach((frame, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = frame.dataset.stage;
    button.addEventListener("click", () => showStep(index));
    stageBar.append(button);
  });
  showStep(0);
}

caseButtons.forEach(button => button.addEventListener("click", () => selectCase(button.dataset.case)));
back.addEventListener("click", () => showStep(step - 1));
forward.addEventListener("click", () => showStep((step + 1) % stageBar.children.length));
selectCase("compatibility");
for (const element of [stageBar, document.querySelector(".playback"), document.querySelector(".case-picker")]) {
  element.hidden = false;
}

document.querySelectorAll("[data-copy]").forEach(button => {
  if (!navigator.clipboard) return;
  button.hidden = false;
  const label = button.textContent;
  let timer;
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    const status = document.querySelector("#copy-status");
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      button.textContent = "Copied";
      status.textContent = "Copied to clipboard.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(source);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "Text selected";
      status.textContent = "Use the copy command to copy the selected text.";
    }
    clearTimeout(timer);
    timer = setTimeout(() => { button.textContent = label; status.textContent = ""; }, 2500);
  });
});
