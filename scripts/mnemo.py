"""Mnemo command line, used by the hooks, the skills and the background worker."""
import argparse
import json
import sys

from mnemo_lib import cli, hooks, notebook, worker


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="mnemo")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("hook").add_argument("event", choices=["session-start", "session-end", "post-tool"])
    background = commands.add_parser("worker")
    background.add_argument("--project", required=True)
    background.add_argument("--transcript", default="")
    commands.add_parser("curate").add_argument("--all", action="store_true")
    commands.add_parser("status")
    commands.add_parser("doctor")
    commands.add_parser("open")
    commands.add_parser("login").add_argument("--browser", choices=notebook.BROWSERS, default="chrome")
    review = commands.add_parser("review")
    review.add_argument("--apply", default="")
    review.add_argument("--discard", default="")
    commands.add_parser("bootstrap").add_argument("step", choices=["audit", "finish"])
    commands.add_parser("ask").add_argument("question", nargs="+")
    config = commands.add_parser("config")
    config.add_argument("key", nargs="?", choices=["business", "notebook", "pr_threshold", "full_review_days"])
    config.add_argument("value", nargs="?")
    args = parser.parse_args(argv)

    if args.command == "hook":
        try:
            hooks.handle(args.event)
        except Exception as error:  # never break a session because of memory upkeep
            print(json.dumps({"systemMessage": f"Mnemo hook failed: {error}"}))
        return 0
    if args.command == "worker":
        worker.run(args.project, args.transcript)
        return 0
    return cli.run(args)


if __name__ == "__main__":
    sys.exit(main())
