import json
from pathlib import Path

from .models import SenderRecord


def save_senders(records: list[SenderRecord], path: str = "senders.json") -> None:
    data = [record.to_dict() for record in records]
    Path(path).write_text(json.dumps(data, indent=2))


def load_senders(path: str = "senders.json") -> list[SenderRecord]:
    data = json.loads(Path(path).read_text())
    return [SenderRecord.from_dict(item) for item in data]


def _load_json_list(path: str) -> list[dict]:
    file = Path(path)
    if not file.exists():
        return []
    return json.loads(file.read_text())


def _append_json_record(record: dict, path: str) -> None:
    records = _load_json_list(path)
    records.append(record)
    Path(path).write_text(json.dumps(records, indent=2))


def load_filter_records(path: str = "filters_created.json") -> list[dict]:
    return _load_json_list(path)


def append_filter_record(record: dict, path: str = "filters_created.json") -> None:
    _append_json_record(record, path)


def load_unsubscribe_records(path: str = "unsubscribed.json") -> list[dict]:
    return _load_json_list(path)


def append_unsubscribe_record(record: dict, path: str = "unsubscribed.json") -> None:
    _append_json_record(record, path)


def load_backlog_records(path: str = "backlog_swept.json") -> list[dict]:
    return _load_json_list(path)


def append_backlog_record(record: dict, path: str = "backlog_swept.json") -> None:
    _append_json_record(record, path)
