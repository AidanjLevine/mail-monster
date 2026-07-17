#!/usr/bin/env python3
import argparse
import sys
from datetime import datetime, timezone

from cli_common import confirm, format_unsubscribe, parse_selection
from core import (
    PlannedUnsubscribe,
    append_unsubscribe_record,
    is_one_click_eligible,
    load_senders,
    plan_unsubscribes,
    unsubscribe_one_click,
)
from core.models import SenderRecord


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Review scanned senders and send RFC 8058 one-click unsubscribe requests to selected senders."
    )
    parser.add_argument("--senders", default="senders.json", help="Path to senders.json from a prior scan")
    parser.add_argument("--output", default="unsubscribed.json", help="Path to the unsubscribe attempt audit log")
    parser.add_argument("--dry-run", action="store_true", help="Show the preview and exit without sending anything")
    parser.add_argument("--select", default=None, help="Non-interactive selection, e.g. '1,3,5-10' or 'min:5'")
    return parser.parse_args()


def print_ranked_list(records: list[SenderRecord]) -> None:
    for i, record in enumerate(records, start=1):
        name = record.display_name or record.email
        methods = format_unsubscribe(record)
        eligible = "  [one-click eligible]" if is_one_click_eligible(record) else ""
        print(f"{i:>4}  {name} <{record.email}>  {record.count:>5}  {methods}{eligible}")


def prompt_selection(records: list[SenderRecord]) -> list[SenderRecord]:
    print()
    print("Select senders to unsubscribe from. Only one-click eligible senders will")
    print("actually be contacted; others will be skipped.")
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


def print_preview(planned: list[PlannedUnsubscribe]) -> tuple[int, int]:
    print()
    print("PREVIEW (nothing sent yet):")
    to_send = 0
    to_skip = 0
    for plan in planned:
        if plan.action == "unsubscribe":
            to_send += 1
            print(f"  [UNSUBSCRIBE]  {plan.display_name} <{plan.email}>")
            print(f"                 POST {plan.url}")
        else:
            to_skip += 1
            print(f"  [SKIP]         {plan.display_name} <{plan.email}>  ({plan.reason})")

    print()
    print(f"{to_send} to unsubscribe, {to_skip} skipped (not one-click eligible).")
    print("This sends one HTTPS POST per sender per RFC 8058. A 2xx response means the")
    print("request was accepted, not a guarantee the sender honors it. This does not")
    print("touch your Google account, use any Gmail scope, or send mail on your behalf.")
    return to_send, to_skip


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

    planned = plan_unsubscribes(selected)
    to_send, _to_skip = print_preview(planned)

    if args.dry_run:
        print()
        print("Dry run: no unsubscribe requests sent.")
        return 0

    if to_send == 0:
        print()
        print("Nothing to send.")
        return 0

    print()
    if not confirm(f"Send these {to_send} unsubscribe requests?"):
        print("Cancelled. No unsubscribe requests sent.")
        return 0

    print()
    print("Sending unsubscribe requests...")
    succeeded = 0
    failed = 0
    to_send_plans = [plan for plan in planned if plan.action == "unsubscribe"]
    selected_by_email = {record.email: record for record in selected}

    for i, plan in enumerate(to_send_plans, start=1):
        result = unsubscribe_one_click(selected_by_email[plan.email])

        append_unsubscribe_record(
            {
                "email": result.email,
                "url": result.url,
                "status": result.status,
                "http_status": result.http_status,
                "error": result.error,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            args.output,
        )

        if result.status == "success":
            succeeded += 1
            print(f"  [{i}/{len(to_send_plans)}] {plan.display_name} <{plan.email}> -> success (HTTP {result.http_status})")
        else:
            failed += 1
            print(f"  [{i}/{len(to_send_plans)}] {plan.display_name} <{plan.email}> -> FAILED: {result.error}")

    print()
    print(f"Done. {succeeded} succeeded, {failed} failed. Audit log saved to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
