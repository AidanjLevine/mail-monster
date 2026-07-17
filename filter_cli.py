#!/usr/bin/env python3
import argparse
import sys
from datetime import datetime, timezone

from googleapiclient.errors import HttpError

from cli_common import confirm, parse_selection
from core import (
    PlannedFilter,
    append_filter_record,
    create_archive_filter,
    list_existing_filters,
    load_senders,
    plan_filters,
)
from core.auth import AuthError, get_service
from core.models import SenderRecord


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Review scanned senders and create Gmail filters that archive future mail from selected senders."
    )
    parser.add_argument("--senders", default="senders.json", help="Path to senders.json from a prior scan")
    parser.add_argument("--credentials", default="credentials.json", help="Path to OAuth client credentials")
    parser.add_argument("--token", default="token.json", help="Path to cached token file")
    parser.add_argument("--output", default="filters_created.json", help="Path to the filter creation audit log")
    parser.add_argument("--dry-run", action="store_true", help="Show the preview and exit without creating anything")
    parser.add_argument("--select", default=None, help="Non-interactive selection, e.g. '1,3,5-10' or 'min:5'")
    return parser.parse_args()


def print_ranked_list(records: list[SenderRecord]) -> None:
    for i, record in enumerate(records, start=1):
        last = record.last_received.strftime("%Y-%m-%d") if record.last_received else "unknown"
        name = record.display_name or record.email
        print(f"{i:>4}  {name} <{record.email}>  {record.count:>5}  {last}")


def prompt_selection(records: list[SenderRecord]) -> list[SenderRecord]:
    print()
    print("Select senders to create archive filters for.")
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


def print_preview(planned: list[PlannedFilter]) -> tuple[int, int]:
    print()
    print("PREVIEW (nothing created yet):")
    to_create = 0
    to_skip = 0
    for plan in planned:
        if plan.action == "create":
            to_create += 1
            print(f"  [CREATE]  {plan.display_name} <{plan.email}>")
        else:
            to_skip += 1
            print(f"  [SKIP]    {plan.display_name} <{plan.email}>  (already has an archive filter: id {plan.existing_filter_id})")

    print()
    print(f"{to_create} to create, {to_skip} already have a matching filter and will be skipped.")
    print("Filters only affect future mail: they archive it out of the inbox but do not")
    print("delete anything, and today's backlog is untouched.")
    return to_create, to_skip


def main() -> int:
    args = parse_args()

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

    print("Checking existing Gmail filters...")
    try:
        existing_filters = list_existing_filters(service)
    except HttpError as e:
        print(f"Gmail API error: {e}", file=sys.stderr)
        return 1

    planned = plan_filters(selected, existing_filters)
    to_create, _to_skip = print_preview(planned)

    if args.dry_run:
        print()
        print("Dry run: no filters created.")
        return 0

    if to_create == 0:
        print()
        print("Nothing to create.")
        return 0

    print()
    if not confirm(f"Create these {to_create} filters?"):
        print("Cancelled. No filters created.")
        return 0

    print()
    print("Creating filters...")
    created = 0
    to_create_plans = [plan for plan in planned if plan.action == "create"]
    for i, plan in enumerate(to_create_plans, start=1):
        try:
            result = create_archive_filter(service, plan.email)
        except HttpError as e:
            print(f"  [{i}/{len(to_create_plans)}] {plan.display_name} <{plan.email}> -> FAILED: {e}")
            continue

        filter_id = result.get("id")
        append_filter_record(
            {
                "email": plan.email,
                "filter_id": filter_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            args.output,
        )
        created += 1
        print(f"  [{i}/{len(to_create_plans)}] {plan.display_name} <{plan.email}> -> created (id {filter_id})")

    print()
    print(f"Done. Created {created} filters. Audit log saved to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
