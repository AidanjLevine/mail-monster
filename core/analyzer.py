import re
from email.utils import parseaddr, parsedate_to_datetime

from .models import SenderRecord

MAX_SAMPLE_SUBJECTS = 3


def parse_from_header(raw_from: str) -> tuple[str, str]:
    display_name, email_addr = parseaddr(raw_from or "")
    return display_name.strip(), email_addr.strip().lower()


def _header_value(headers: list[dict], name: str) -> str | None:
    for header in headers:
        if header.get("name", "").lower() == name.lower():
            return header.get("value")
    return None


def _parse_date(raw_date: str | None):
    if not raw_date:
        return None
    try:
        return parsedate_to_datetime(raw_date)
    except (TypeError, ValueError):
        return None


def _parse_unsubscribe(list_unsubscribe: str | None, list_unsubscribe_post: str | None):
    mailto = None
    url = None

    if list_unsubscribe:
        for match in re.findall(r"<([^>]+)>", list_unsubscribe):
            lowered = match.lower()
            if lowered.startswith("mailto:") and mailto is None:
                mailto = match
            elif lowered.startswith(("http://", "https://")) and url is None:
                url = match

    one_click = bool(list_unsubscribe_post and "one-click" in list_unsubscribe_post.lower())

    return mailto, url, one_click


def analyze_messages(messages: list[dict]) -> list[SenderRecord]:
    grouped: dict[str, SenderRecord] = {}

    for message in messages:
        headers = message.get("payload", {}).get("headers", [])

        raw_from = _header_value(headers, "From")
        display_name, email_addr = parse_from_header(raw_from)
        if not email_addr:
            continue

        subject = _header_value(headers, "Subject") or "(no subject)"
        received = _parse_date(_header_value(headers, "Date"))
        list_unsubscribe = _header_value(headers, "List-Unsubscribe")
        list_unsubscribe_post = _header_value(headers, "List-Unsubscribe-Post")
        mailto, url, one_click = _parse_unsubscribe(list_unsubscribe, list_unsubscribe_post)

        record = grouped.get(email_addr)
        if record is None:
            record = SenderRecord(
                email=email_addr,
                display_name=display_name or email_addr,
                count=0,
                last_received=None,
            )
            grouped[email_addr] = record

        record.count += 1
        record.message_ids.append(message["id"])

        if received and (record.last_received is None or received > record.last_received):
            record.last_received = received

        if len(record.sample_subjects) < MAX_SAMPLE_SUBJECTS and subject not in record.sample_subjects:
            record.sample_subjects.append(subject)

        if list_unsubscribe:
            record.has_list_unsubscribe = True
        if mailto and not record.unsubscribe_mailto:
            record.unsubscribe_mailto = mailto
        if url and not record.unsubscribe_url:
            record.unsubscribe_url = url
        if one_click:
            record.one_click_supported = True

    return sorted(grouped.values(), key=lambda r: r.count, reverse=True)
