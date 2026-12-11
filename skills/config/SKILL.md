---
name: config
description: Show or change Mnemo settings (business name, PR threshold, days between full reviews) and queue status.
disable-model-invocation: true
argument-hint: "[business|notebook|pr_threshold|full_review_days] [value]"
allowed-tools: Bash(uv run --no-project *)
---

# Settings and status

- Show: `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config` and `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" status`.
- Use a notebook you already have: `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config notebook <id or id prefix>`; everything is resent to it.
- Change: `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config <key> <value>` (arguments: $ARGUMENTS).

`business` groups this repository with others in the same notebook: give them the same name.
