---
name: review
description: Show the changes Mnemo wants to make that need approval, and apply the approved ones.
disable-model-invocation: true
model: sonnet
allowed-tools: Bash(uv run --no-project *)
---

# Approve pending changes

1. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" review` and show every item to the user.
2. Ask once which to apply and which to discard. Wait for the answer.
3. Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" review --apply <ids|all> --discard <ids>`, leaving out an option with no ids.

Ids are renumbered after each run, so approve and discard in a single command.
