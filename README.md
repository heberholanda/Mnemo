# Mnemo

A Claude Code plugin that curates project memory: it keeps local memory and documentation files concise and current, and mirrors them to a NotebookLM notebook.

Named after Mnemosyne, the Greek goddess of memory.

**Status:** design phase. Nothing to install yet.

## Principles

- Local files are the source of truth. NotebookLM is a mirror.
- Writes are automatic and happen in the background. Reads happen only when you ask.
- Sync is batched, never on every change.
- Documentation, decisions and specs are synced. Source code is not.
