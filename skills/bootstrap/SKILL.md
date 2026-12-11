---
name: bootstrap
description: Set up Mnemo for this project. Audits the documentation, asks for approval, then creates and fills the notebook.
disable-model-invocation: true
model: sonnet
allowed-tools: Bash(uv run --no-project *)
---

# Bootstrap this project

1. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" bootstrap audit`. It can take several minutes, so use a 600000 ms timeout. Nothing is modified or sent.
2. Show the user the whole report and every proposed change with its number.
3. Ask once which changes to apply: all, some numbers, or none. Wait for the answer.
4. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" review --apply <ids|all>` for the approved ones and `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" review --discard <ids|all>` for the rest. Skip a command that has no ids.
5. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" bootstrap finish`. It consolidates the documents into theme files, creates the notebook and fills it.
6. Report the result. If the sync failed because NotebookLM is not signed in, tell the user to run this once, then `/mnemo:curate`:
   `uvx --from "notebooklm-py[browser]==0.8.7" notebooklm login`

Never apply a change the user did not approve.
