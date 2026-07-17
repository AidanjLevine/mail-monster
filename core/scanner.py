from collections.abc import Callable

METADATA_HEADERS = ["From", "Subject", "Date", "List-Unsubscribe", "List-Unsubscribe-Post"]
PAGE_SIZE = 100


def build_query(query: str, lookback: str) -> str:
    parts = [p for p in (query, lookback) if p]
    return " ".join(parts)


def fetch_message_ids(
    service,
    query: str,
    max_messages: int,
    progress_callback: Callable[[str], None] | None = None,
) -> list[str]:
    ids: list[str] = []
    page_token = None

    while len(ids) < max_messages:
        remaining = max_messages - len(ids)
        response = (
            service.users()
            .messages()
            .list(userId="me", q=query, maxResults=min(remaining, PAGE_SIZE), pageToken=page_token)
            .execute()
        )

        batch = response.get("messages", [])
        ids.extend(m["id"] for m in batch)

        if progress_callback:
            progress_callback(f"Found {len(ids)} messages so far...")

        page_token = response.get("nextPageToken")
        if not page_token or not batch:
            break

    return ids[:max_messages]


def fetch_message_metadata(service, message_id: str) -> dict:
    return (
        service.users()
        .messages()
        .get(userId="me", id=message_id, format="metadata", metadataHeaders=METADATA_HEADERS)
        .execute()
    )


def fetch_messages(
    service,
    query: str,
    max_messages: int,
    progress_callback: Callable[[str], None] | None = None,
) -> list[dict]:
    ids = fetch_message_ids(service, query, max_messages, progress_callback)

    messages = []
    for i, message_id in enumerate(ids, start=1):
        messages.append(fetch_message_metadata(service, message_id))
        if progress_callback and i % 25 == 0:
            progress_callback(f"Fetched {i}/{len(ids)} messages...")

    if progress_callback:
        progress_callback(f"Fetched {len(messages)}/{len(ids)} messages.")

    return messages
