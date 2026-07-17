import urllib.error
import urllib.request
from dataclasses import dataclass

from .models import SenderRecord

USER_AGENT = "gmail-cleanup-tool/1.0 (one-click unsubscribe, RFC 8058)"
TIMEOUT_SECONDS = 10
ONE_CLICK_BODY = b"List-Unsubscribe=One-Click"


@dataclass
class UnsubscribeResult:
    email: str
    url: str | None
    status: str  # "success", "http_error", "network_error"
    http_status: int | None
    error: str | None


@dataclass
class PlannedUnsubscribe:
    email: str
    display_name: str
    action: str  # "unsubscribe" or "skip"
    url: str | None = None
    reason: str | None = None


def is_one_click_eligible(record: SenderRecord) -> bool:
    return bool(
        record.one_click_supported
        and record.unsubscribe_url
        and record.unsubscribe_url.lower().startswith("https://")
    )


def _skip_reason(record: SenderRecord) -> str:
    if not record.has_list_unsubscribe:
        return "no List-Unsubscribe header"
    if not record.one_click_supported:
        return "no one-click support (List-Unsubscribe-Post header missing)"
    if not record.unsubscribe_url:
        return "no unsubscribe URL"
    return "unsubscribe URL is not https"


def plan_unsubscribes(selected_records: list[SenderRecord]) -> list[PlannedUnsubscribe]:
    plans = []
    for record in selected_records:
        if is_one_click_eligible(record):
            plans.append(
                PlannedUnsubscribe(record.email, record.display_name, "unsubscribe", url=record.unsubscribe_url)
            )
        else:
            plans.append(
                PlannedUnsubscribe(record.email, record.display_name, "skip", reason=_skip_reason(record))
            )
    return plans


def unsubscribe_one_click(record: SenderRecord) -> UnsubscribeResult:
    url = record.unsubscribe_url
    request = urllib.request.Request(
        url,
        data=ONE_CLICK_BODY,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": USER_AGENT,
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
            if 200 <= status < 300:
                return UnsubscribeResult(record.email, url, "success", status, None)
            return UnsubscribeResult(record.email, url, "http_error", status, f"Unexpected status {status}")
    except urllib.error.HTTPError as e:
        return UnsubscribeResult(record.email, url, "http_error", e.code, str(e))
    except urllib.error.URLError as e:
        return UnsubscribeResult(record.email, url, "network_error", None, str(e.reason))
    except Exception as e:
        return UnsubscribeResult(record.email, url, "network_error", None, str(e))
