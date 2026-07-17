from dataclasses import dataclass

from .models import SenderRecord

ARCHIVE_REMOVE_LABELS = ["INBOX"]


@dataclass
class PlannedFilter:
    email: str
    display_name: str
    action: str
    existing_filter_id: str | None = None


def list_existing_filters(service) -> list[dict]:
    response = service.users().settings().filters().list(userId="me").execute()
    return response.get("filter", [])


def _existing_archive_filter_id(existing_filters: list[dict], email: str) -> str | None:
    email = email.lower()
    for filter_resource in existing_filters:
        criteria = filter_resource.get("criteria", {})
        action = filter_resource.get("action", {})
        from_value = (criteria.get("from") or "").lower()
        if from_value == email and "INBOX" in action.get("removeLabelIds", []):
            return filter_resource.get("id")
    return None


def plan_filters(selected_records: list[SenderRecord], existing_filters: list[dict]) -> list[PlannedFilter]:
    plans = []
    for record in selected_records:
        existing_id = _existing_archive_filter_id(existing_filters, record.email)
        if existing_id:
            plans.append(PlannedFilter(record.email, record.display_name, "skip_exists", existing_id))
        else:
            plans.append(PlannedFilter(record.email, record.display_name, "create"))
    return plans


def create_archive_filter(service, email: str) -> dict:
    body = {
        "criteria": {"from": email},
        "action": {"removeLabelIds": ARCHIVE_REMOVE_LABELS},
    }
    return service.users().settings().filters().create(userId="me", body=body).execute()
