# Mnemo

A Claude Code plugin that curates project memory. It keeps your documentation and memory files current and mirrors them to a NotebookLM notebook, one per business.

Named after Mnemosyne, the Greek goddess of memory.

## What it does

- **Local files are the source of truth.** NotebookLM is a mirror.
- **Writes are automatic, reads are on demand.** Mnemo never queries NotebookLM unless you ask.
- **No waiting.** Hooks start a background process and return.
- **Batched.** It syncs when a session ends or a pull request is merged or closed.
- **Nothing is lost.** Failed uploads stay in a queue on disk and are retried.

## Requirements

- Claude Code, signed in.
- [uv](https://docs.astral.sh/uv/) and git on your `PATH`.
- A Google account for NotebookLM. `/mnemo:setup` signs you in: it opens a browser window and saves the session when you finish.

## Install

```
/plugin marketplace add heberholanda/Mnemo
/plugin install mnemo@mnemo
```

Then, in each project, run `/mnemo:setup`. It asks which browser to sign in with, which business the repository belongs to, and whether to create a notebook or use one you already have. It finishes by offering to run `/mnemo:bootstrap`.

`/mnemo:bootstrap` audits the documentation and shows a report. Nothing is changed or uploaded before you approve. Until a project is bootstrapped, Mnemo does nothing in it.

## Commands

| Command | What it does |
|---|---|
| `/mnemo:setup` | Guided sign-in, business and notebook. |
| `/mnemo:bootstrap` | Audit, approve, consolidate and create the notebook. |
| `/mnemo:curate [all]` | Full review and sync now. |
| `/mnemo:review` | Approve or discard changes Mnemo may not make alone. |
| `/mnemo:ask <question>` | Ask the notebook, with sources. |
| `/mnemo:config` | Settings and queue status. |

## Reviews

| Review | Model | When |
|---|---|---|
| Light | Haiku | Session end or closed PR, only for what changed. |
| Full | Sonnet | Weekly, every 10 merged PRs, or `/mnemo:curate`. |

Uploading uses no model. Reviews count against your Claude usage.

Mnemo may fix dates, add status notes and remove exact duplicates on its own. It commits those changes alone and never pushes. It only touches files that git tracks and that have no pending changes. Everything else waits for `/mnemo:review`.

## Configuration

Optional. By default the business is the repository name. To share one notebook between repositories, run `/mnemo:config business <name>` in each.

Settings and data live in `~/.mnemo/`; set `MNEMO_HOME` to move them. See [docs/architecture.md](docs/architecture.md).

## What leaves your machine

- Markdown, reStructuredText, AsciiDoc and text files of the project, and Claude Code memories of type `project` or `reference`, are read by the reviewer (Claude).
- Without a handoff plugin, the text of a finished session (no tool output) is also read by the reviewer to summarize it.
- The consolidated theme files are uploaded to NotebookLM.
- Source code is not uploaded. During `/mnemo:bootstrap` the reviewer may read it to check the documentation.

Common token and password formats are redacted first. This is a safety net, not a guarantee: keep secrets out of documentation.

## Limitations

- [notebooklm-py](https://github.com/teng-lin/notebooklm-py) uses unofficial Google APIs and can break when NotebookLM changes. Changes stay queued until it works again.
- PRs merged on the web are counted after you pull them.
- NotebookLM cannot edit a source in place, so each update adds a new source and deletes the previous one.

## Development

```sh
python -m unittest discover -s tests
```

## License

MIT
