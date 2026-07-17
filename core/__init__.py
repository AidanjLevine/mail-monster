from .backlog import SweepPreview, SweepResult, count_inbox_messages, preview_sweep, sweep_sender
from .filters import PlannedFilter, create_archive_filter, list_existing_filters, plan_filters
from .models import SenderRecord
from .pipeline import scan_inbox
from .storage import (
    append_backlog_record,
    append_filter_record,
    append_unsubscribe_record,
    load_backlog_records,
    load_filter_records,
    load_senders,
    load_unsubscribe_records,
    save_senders,
)
from .unsubscribe import PlannedUnsubscribe, UnsubscribeResult, is_one_click_eligible, plan_unsubscribes, unsubscribe_one_click

__all__ = [
    "SenderRecord",
    "scan_inbox",
    "save_senders",
    "load_senders",
    "PlannedFilter",
    "list_existing_filters",
    "plan_filters",
    "create_archive_filter",
    "append_filter_record",
    "load_filter_records",
    "PlannedUnsubscribe",
    "UnsubscribeResult",
    "is_one_click_eligible",
    "plan_unsubscribes",
    "unsubscribe_one_click",
    "append_unsubscribe_record",
    "load_unsubscribe_records",
    "SweepPreview",
    "SweepResult",
    "count_inbox_messages",
    "preview_sweep",
    "sweep_sender",
    "append_backlog_record",
    "load_backlog_records",
]
