#!/usr/bin/env python3
import argparse
import sys
from datetime import datetime, timezone

from googleapiclient.errors import HttpError

from cli_common import confirm, parse_selection
from core import append_backlog_record, load_senders, preview_sweep, sweep_sender
from core.auth import AuthError, get_service
from core.backlog import PAST_TENSE, SweepPreview
from core.models import SenderRecord


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sweep the existing inbox backlog for selected senders: archive (default) or trash."
    )
    parser.add_argument("--senders", default="senders.json", help="Path to senders.json from a prior scan")
    parser.add_argument("--credentials", default="credentials.json", help="Path to OAuth client credentials")
    parser.add_argument("--token", default="token.json", help="Path to cached token file")
    parser.add_argument("--output", default="backlog_swept.json", help="Path to the sweep audit log")
    parser.add_argument("--dry-run", action="store_true", help="Show the live-count preview and exit without acting")
    parser.add_argument("--select", default=None, help="Non-interactive selection, e.g. '1,3,5-10' or 'min:5'")
    parser.add_argument(
        "--trash",
        action="store_true",
        help="Move matching messages to Trash instead of archiving. Requires typing TRASH to confirm.",
    )
    return parser.parse_args()


def print_ranked_list(records: list[SenderRecord]) -> None:
    for i, record in enumerate(records, start=1):
        last = record.last_received.strftime("%Y-%m-%d") if record.last_received else "unknown"
        name = record.display_name or record.email
        print(f"{i:>4}  {name} <{record.email}>  {last}")


def prompt_selection(records: list[SenderRecord]) -> list[SenderRecord]:
    print()
    print("Select senders for the backlog sweep.")
    print('Enter indexes/ranges (e.g. 1,3,5-10) or "min:N" for all with count >= N.')
    while True:
        raw = input("> ")
        try:
            selected_idx = parse_selection(raw, records)
        except ValueError:
            print("Could not parse that. Try something like 1,3,5-10 or min:5.")
            continue
        if not selected_idx:
            print("No senders matched. Try again.")
            continue
        return [records[i] for i in selected_idx]


def print_preview(previews: list[SweepPreview], action: str) -> int:
    print()
    print("PREVIEW (live counts, nothing changed yet):")
    total = 0
    for preview in previews:
        total += preview.count
        print(f"  {preview.display_name} <{preview.email}>  {preview.count:>5} messages currently in inbox")

    print()
    print(f"TOTAL: {total} messages across {len(previews)} senders will be {PAST_TENSE[action].upper()}.")
    if action == "trash":
        print("Trashed messages move to Gmail Trash and are permanently deleted after about")
        print("30 days unless you restore them first. This is NOT the same as archiving, and")
        print("this tool cannot undo it once sent.")
    else:
        print("Messages stay in All Mail and are fully recoverable; nothing is deleted.")
    return total


def main() -> int:
    args = parse_args()
    action = "trash" if args.trash else "archive"

    try:
        records = load_senders(args.senders)
    except FileNotFoundError:
        print(f"Could not find {args.senders}. Run cli.py first to scan your inbox.", file=sys.stderr)
        return 1

    if not records:
        print("No senders found in the input file.")
        return 0

    print(f"Loaded {len(records)} senders from {args.senders}")
    print()
    print_ranked_list(records)

    if args.select:
        try:
            selected_idx = parse_selection(args.select, records)
        except ValueError:
            print(f"Could not parse --select value: {args.select!r}", file=sys.stderr)
            return 1
        if not selected_idx:
            print("No senders matched --select.", file=sys.stderr)
            return 1
        selected = [records[i] for i in selected_idx]
        print(f"\nSelected {len(selected)} senders via --select.")
    else:
        selected = prompt_selection(records)
        print(f"\nSelected {len(selected)} senders.")

    def progress(message: str) -> None:
        print(f"  {message}")

    try:
        service = get_service(args.credentials, args.token, progress)
    except AuthError as e:
        print(f"Authentication error: {e}", file=sys.stderr)
        return 1

    print("Checking live inbox counts...")
    try:
        previews = preview_sweep(service, selected, progress)
    except HttpError as e:
        print(f"Gmail API error: {e}", file=sys.stderr)
        return 1

    total = print_preview(previews, action)

    if args.dry_run:
        print()
        print(f"Dry run: no messages {PAST_TENSE[action]}.")
        return 0

    if total == 0:
        print()
        print("Nothing to sweep.")
        return 0

    print()
    if not confirm(f"{action.capitalize()} these {total} messages?"):
        print(f"Cancelled. No messages were {PAST_TENSE[action]}.")
        return 0

    if action == "trash":
        print()
        typed = input("This is a TRASH action. Type TRASH (all caps, exactly) to confirm: ")
        if typed != "TRASH":
            print("Confirmation text did not match. Cancelled. No messages were trashed.")
            return 0

    print()
    print("Sweeping...")
    total_affected = 0
    for i, record in enumerate(selected, start=1):
        result = sweep_sender(service, record.email, action, progress)

        append_backlog_record(
            {
                "email": result.email,
                "action": result.action,
                "affected": result.affected,
                "errors": result.errors,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            args.output,
        )

        total_affected += result.affected
        status = f"{result.affected} {PAST_TENSE[action]}"
        if result.errors:
            status += f", {len(result.errors)} error(s)"
        print(f"  [{i}/{len(selected)}] {record.display_name} <{record.email}> -> {status}")

    print()
    print(f"Done. {total_affected} messages {PAST_TENSE[action]} across {len(selected)} senders. Audit log saved to {args.output}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
