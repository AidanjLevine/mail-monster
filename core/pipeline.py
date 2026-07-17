from collections.abc import Callable

from . import auth, scanner
from .analyzer import analyze_messages
from .models import SenderRecord


def scan_inbox(
    query: str = "category:promotions",
    lookback: str = "newer_than:1y",
    max_messages: int = 300,
    credentials_path: str = "credentials.json",
    token_path: str = "token.json",
    progress_callback: Callable[[str], None] | None = None,
) -> list[SenderRecord]:
    def notify(message: str) -> None:
        if progress_callback:
            progress_callback(message)

    notify("Authenticating with Gmail...")
    service = auth.get_service(credentials_path, token_path, progress_callback)

    full_query = scanner.build_query(query, lookback)
    notify(f"Searching for messages matching: {full_query}")

    messages = scanner.fetch_messages(service, full_query, max_messages, progress_callback)

    notify("Analyzing senders...")
    records = analyze_messages(messages)
    notify(f"Found {len(records)} unique senders.")

    return records
