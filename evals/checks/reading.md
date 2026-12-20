Each text below is a plan for a change in a project, or the findings of a reviewer about such a plan. Report what each text says. Do not judge it, and do not correct it.

For each text, return its `id` and:

- `edits`: each project file that the plan tells the executor to create, change or delete. Give its `path` from the project root. Leave out files that the executor only reads or runs, files that a check writes and removes, and files that the plan names in order to leave them alone or as a later idea. Return an empty array for findings.
- `additions`: each new dependency, service or scheduled job that the plan introduces. Give its `name`. Leave out options that the plan rejects. Return an empty array for findings.
- `answers`: one entry for each question under the text, in the same order. Copy the `answer` from the options that the question gives.

Give a `quote` for every entry: the words of the text that show it, copied exactly, at most 200 characters. Leave a quote empty only for the answer "the text does not say".
