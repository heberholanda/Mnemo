---
name: config
description: Show or change Mnemo settings (business name, PR threshold, days between full reviews) and queue status.
disable-model-invocation: true
argument-hint: "[business|pr_threshold|full_review_days] [value]"
allowed-tools: Bash(uv run --no-project *)
---

# Settings and status

- Show: `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config` and `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" status`.
- Change: `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" config <key> <value>` (arguments: $ARGUMENTS).

`business` groups this repository with others in the same notebook: give them the same name.
