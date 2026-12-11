---
name: bootstrap
description: Organize this project's memory with Mnemo. Audits the documentation, asks for approval, then creates and fills the notebook. Use only when the user runs /mnemo:bootstrap or agrees to it at the end of /mnemo:setup.
model: sonnet
allowed-tools: Bash(uv run --no-project *)
---

# Bootstrap this project

0. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" doctor`. If `signed_in` is false, follow the steps of `/mnemo:setup` first (sign-in only); do not start the audit without it.
1. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" bootstrap audit`. It can take several minutes, so use a 600000 ms timeout. Nothing is modified or sent.
2. Show the user the whole report and every proposed change with its number.
3. Ask once which changes to apply: all, some numbers, or none. Wait for the answer.
4. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" review --apply <ids|all>` for the approved ones and `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" review --discard <ids|all>` for the rest. Skip a command that has no ids.
5. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" bootstrap finish`. It consolidates the documents into theme files, creates the notebook and fills it.
6. Report the result and show the notebook link from `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" status`. Ask whether to open it in the browser; if yes, run the same script with `open`.
7. If the sync failed because the sign-in expired, follow `/mnemo:setup`, then run `/mnemo:curate`.

Never apply a change the user did not approve.
