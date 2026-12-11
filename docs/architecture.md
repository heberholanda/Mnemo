# Mnemo architecture

**Status:** approved.

## Components

| Part | Runs | Job |
|---|---|---|
| Hooks (`SessionEnd`, `SessionStart`, `PostToolUse` on `gh pr merge/close`) | inside Claude Code | Start the worker detached and return at once. `SessionStart` also shows pending warnings. |
| Worker (Python, run with `uv`) | background process | Detect changed files, run reviews, enqueue, send the queue. |
| Reviewer (`claude -p`) | started by the worker | Light review with Haiku, full review with Sonnet. Never Opus. |
| NotebookLM client ([notebooklm-py](https://github.com/teng-lin/notebooklm-py)) | called by the worker | Create notebooks, add and delete sources. No model involved. |
| Skills | on demand | `/mnemo:bootstrap`, `/mnemo:curate`, `/mnemo:ask`, `/mnemo:review`, `/mnemo:config`. |

The reviewer runs with `MNEMO_CHILD=1`, and every hook exits immediately when it is set, so reviews cannot trigger themselves.

## Triggers

- **Light review and sync:** session end, and after `gh pr merge` or `gh pr close`.
- **Full review:** more than 7 days since the last one, 10 merged PRs since the last one (configurable), or `/mnemo:curate`. Checked at session start and end; no OS scheduler.
- **PRs merged on the web:** noticed at the next session by reading git history.

## Data on disk

```
~/.mnemo/
  config.json                  optional; maps repositories to a business
  projects.json                every project Mnemo knows, for "curate all"
  businesses/<business>/
    themes/<theme>.md          consolidated, one section per repository
    state.json                 notebook id, source ids, content hashes
    queue/<theme>.json         one item per file, so newer changes replace older ones
    pending-report.md          changes waiting for approval
```

State lives outside the plugin folder, so plugin updates keep it, and outside repositories, so business names never reach a public repo. Without configuration, the business name is the repository name.

Themes: `architecture`, `decisions`, `product`, `competitors`, `roadmap`, `specs`, `operations`. Empty themes are not created.

Each recorded fact carries a date and a status:

```
- [2026-12-11 · active · repo-name] Fact or decision.
- [2026-11-02 · superseded by 2026-12-11 · repo-name] Older fact.
```

Queue item:

```json
{"theme": "decisions", "sha256": "...", "enqueued_at": "...", "attempts": 0, "last_error": null}
```

The file content is read at send time, so the latest version is always the one sent.

## Sync

NotebookLM cannot edit a text source in place. To update one, Mnemo adds the new version, waits until it is processed, then deletes the old one. Unchanged hashes are skipped. Mnemo only deletes sources it created, so research you add to a notebook is left alone.

A failed item stays in the queue. After a second failure, the next session start shows one line with the pending count and age.

## Curation rules

Allowed without asking: fix dates, merge duplicates, mark items superseded or obsolete. Deleting a file or rewriting an active decision goes to `pending-report.md` and waits for `/mnemo:review`.

Automatic fixes to project documentation are committed by Mnemo on their own, touching only those files, and never pushed. Files with uncommitted changes are left alone.

Only documentation, decisions and specs are synced. Source code, logs and generated files are not.

## Handoff integration

If a handoff plugin is present (for example `auto-handoff`, which writes `docs/handoffs/`), the review reads its latest briefing. Otherwise Mnemo summarizes the session transcript itself (text only, redacted), keeping one briefing per repository.

## Requirements and risks

- Requires `uv`, and a one-time `notebooklm login`.
- notebooklm-py uses unofficial Google APIs and may break. The queue holds changes until it works again.
- Claude Code gives plugin `SessionEnd` hooks about 1.5 s. Whether a detached process survives session exit is undocumented, so it is verified first.
- Background reviews count against your Claude usage.
