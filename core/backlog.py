import time
from collections.abc import Callable
from dataclasses import dataclass, field

from googleapiclient.errors import HttpError

from .models import SenderRecord

PAGE_SIZE = 100
BATCH_MODIFY_SIZE = 1000
MAX_RETRIES = 5
RETRYABLE_STATUS = {429, 500, 502, 503}
PAST_TENSE = {"archive": "archived", "trash": "trashed"}


@dataclass
class SweepResult:
    email: str
    action: str  # "archive" or "trash"
    affected: int
    errors: list[str] = field(default_factory=list)


@dataclass
class SweepPreview:
    email: str
    display_name: str
    count: int


def build_inbox_query(email: str) -> str:
    return f"from:{email} in:inbox"


def _execute_with_backoff(request):
    delay = 1.0
    for attempt in range(MAX_RETRIES):
        try:
            return request.execute()
        except HttpError as e:
            status = e.resp.status if e.resp else None
            if status in RETRYABLE_STATUS and attempt < MAX_RETRIES - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise


def _list_inbox_message_ids(service, email: str) -> list[str]:
    query = build_inbox_query(email)
    ids: list[str] = []
    page_token = None

    while True:
        request = service.users().messages().list(
            userId="me", q=query, maxResults=PAGE_SIZE, pageToken=page_token
        )
        response = _execute_with_backoff(request)
        ids.extend(m["id"] for m in response.get("messages", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return ids


def count_inbox_messages(service, email: str) -> int:
    return len(_list_inbox_message_ids(service, email))


def preview_sweep(
    service,
    records: list[SenderRecord],
    progress_callback: Callable[[str], None] | None = None,
) -> list[SweepPreview]:
    previews = []
    for record in records:
        count = count_inbox_messages(service, record.email)
        if progress_callback:
            progress_callback(f"{record.display_name} <{record.email}>: {count} in inbox")
        previews.append(SweepPreview(record.email, record.display_name, count))
    return previews


def _chunk(items: list[str], size: int):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def _archive_ids(service, ids: list[str]) -> tuple[int, list[str]]:
    affected = 0
    errors = []
    for batch in _chunk(ids, BATCH_MODIFY_SIZE):
        request = service.users().messages().batchModify(
            userId="me", body={"ids": batch, "removeLabelIds": ["INBOX"]}
        )
        try:
            _execute_with_backoff(request)
            affected += len(batch)
        except HttpError as e:
            errors.append(str(e))
    return affected, errors


def _trash_ids(service, ids: list[str]) -> tuple[int, list[str]]:
    affected = 0
    errors = []
    for message_id in ids:
        request = service.users().messages().trash(userId="me", id=message_id)
        try:
            _execute_with_backoff(request)
            affected += 1
        except HttpError as e:
            errors.append(f"{message_id}: {e}")
    return affected, errors


def sweep_sender(
    service,
    email: str,
    action: str,
    progress_callback: Callable[[str], None] | None = None,
) -> SweepResult:
    ids = _list_inbox_message_ids(service, email)
    if not ids:
        return SweepResult(email, action, 0, [])

    if action == "trash":
        affected, errors = _trash_ids(service, ids)
    else:
        affected, errors = _archive_ids(service, ids)

    if progress_callback:
        progress_callback(f"{email}: {affected}/{len(ids)} {PAST_TENSE[action]}")

    return SweepResult(email, action, affected, errors)


def _intersect_with_live_inbox(service, email: str, message_ids: list[str]) -> list[str]:
    live_ids = set(_list_inbox_message_ids(service, email))
    return [mid for mid in message_ids if mid in live_ids]


def count_inbox_messages_from_ids(service, email: str, message_ids: list[str]) -> int:
    return len(_intersect_with_live_inbox(service, email, message_ids))


def preview_sweep_by_ids(
    service,
    records: list[SenderRecord],
    progress_callback: Callable[[str], None] | None = None,
) -> list[SweepPreview]:
    previews = []
    for record in records:
        count = count_inbox_messages_from_ids(service, record.email, record.message_ids)
        if progress_callback:
            progress_callback(f"{record.display_name} <{record.email}>: {count} in inbox (sample)")
        previews.append(SweepPreview(record.email, record.display_name, count))
    return previews


def sweep_sender_by_ids(
    service,
    email: str,
    message_ids: list[str],
    action: str,
    progress_callback: Callable[[str], None] | None = None,
) -> SweepResult:
    target_ids = _intersect_with_live_inbox(service, email, message_ids)
    if not target_ids:
        return SweepResult(email, action, 0, [])

    if action == "trash":
        affected, errors = _trash_ids(service, target_ids)
    else:
        affected, errors = _archive_ids(service, target_ids)

    if progress_callback:
        progress_callback(f"{email}: {affected}/{len(target_ids)} {PAST_TENSE[action]}")

    return SweepResult(email, action, affected, errors)
