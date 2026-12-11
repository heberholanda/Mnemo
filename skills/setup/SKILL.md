---
name: setup
description: Guided setup of Mnemo for this project: NotebookLM sign-in, business name and notebook. Use when the user runs /mnemo:setup, or when Mnemo reports that the NotebookLM sign-in expired.
allowed-tools: Bash(uv run --no-project *)
---

# Guided setup

Ask with AskUserQuestion, one short question at a time, recommended option first. Never ask about something already settled. Never ask the user to type a command: run it yourself.

## 1. Check

Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" doctor` and read the JSON. If `uv` or `git` is false, say what to install and stop.

## 2. Sign-in (skip when `signed_in` is true)

Ask which browser to use:
- **Chrome (Recommended)**: uses the one already installed.
- **Microsoft Edge**: for accounts that require it.
- **Bundled Chromium**: downloads about 170 MB the first time.

Then run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" login --browser <chrome|msedge|chromium>` with the Bash tool's `run_in_background` set to true, and tell the user a browser window is opening: sign in with the Google account for NotebookLM and the window closes by itself (up to 5 minutes). When it finishes, run `doctor` again. If `signed_in` is still false, show `sign_in_problem` and offer to try again with another browser.

## 3. Business

`project.business` is the notebook this repository feeds. Ask:
- **Keep "<business>" (Recommended)**.
- **Join "<other>"** for up to two names in `known_businesses`: several repositories share one notebook.
- Other: a new name.

If it changes, run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config business "<name>"`.

## 4. Notebook (skip when `notebook` is set)

Ask:
- **Create a new one (Recommended)**: nothing to do, it is created on the first sync as "Mnemo · <business>".
- **Use one I already have**: only when `notebooks` is not empty. Ask which, listing up to four titles (the user can type another). Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config notebook <id>`.

## 5. Finish

If the notebook exists, show its link and ask whether to open it in the browser; if yes, run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" open`.
Summarize in three lines: account signed in, business, notebook. Then ask whether to run `/mnemo:bootstrap` now; if yes, follow the steps of that skill.
