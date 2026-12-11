---
name: curate
description: Run the full memory review and sync now, for this project or, with "all", for every project.
disable-model-invocation: true
argument-hint: "[all]"
model: sonnet
allowed-tools: Bash(uv run --no-project *)
---

# Full review and sync

Run `uv run --no-project "${CLAUDE_PLUGIN_ROOT}/scripts/mnemo.py" curate`, adding `--all` if the arguments say `all` (arguments: $ARGUMENTS). Use a 600000 ms timeout.
Report what was reviewed, what was sent and what stayed queued. If changes await approval, mention `/mnemo:review`.
