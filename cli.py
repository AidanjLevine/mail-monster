#!/usr/bin/env python3
import argparse
import sys

from googleapiclient.errors import HttpError

from cli_common import format_unsubscribe
from core import save_senders, scan_inbox
from core.auth import AuthError
from core.models import SenderRecord


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scan your Gmail inbox and rank bulk/subscription senders by volume."
    )
    parser.add_argument("--query", default="category:promotions", help="Gmail search query (default: category:promotions)")
    parser.add_argument("--lookback", default="newer_than:1y", help="Gmail lookback filter (default: newer_than:1y)")
    parser.add_argument("--max-messages", type=int, default=300, help="Maximum messages to scan (default: 300)")
    parser.add_argument("--credentials", default="credentials.json", help="Path to OAuth client credentials")
    parser.add_argument("--token", default="token.json", help="Path to cached token file")
    parser.add_argument("--output", default="senders.json", help="Path to save full results (default: senders.json)")
    parser.add_argument("--top", type=int, default=25, help="Number of senders to display (default: 25)")
    return parser.parse_args()


def print_table(records: list[SenderRecord], top: int) -> None:
    rows = records[:top]
    if not rows:
        print("No senders found.")
        return

    name_width = min(max(len(r.display_name or r.email) for r in rows), 40)
    name_width = max(name_width, 20)

    header = f"{'SENDER':<{name_width}}  {'COUNT':>5}  {'LAST RECEIVED':<12}  UNSUBSCRIBE"
    print(header)
    print("-" * len(header))

    for record in rows:
        name = (record.display_name or record.email)[:name_width]
        last = record.last_received.strftime("%Y-%m-%d") if record.last_received else "unknown"
        print(f"{name:<{name_width}}  {record.count:>5}  {last:<12}  {format_unsubscribe(record)}")


def main() -> int:
    args = parse_args()

    def progress(message: str) -> None:
        print(f"  {message}")

    try:
        records = scan_inbox(
            query=args.query,
            lookback=args.lookback,
            max_messages=args.max_messages,
            credentials_path=args.credentials,
            token_path=args.token,
            progress_callback=progress,
        )
    except AuthError as e:
        print(f"Authentication error: {e}", file=sys.stderr)
        return 1
    except HttpError as e:
        print(f"Gmail API error: {e}", file=sys.stderr)
        return 1

    save_senders(records, args.output)

    print()
    print_table(records, args.top)
    print()
    print(f"Full results for {len(records)} senders saved to {args.output}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
