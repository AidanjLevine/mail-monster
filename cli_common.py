from core.models import SenderRecord


def format_unsubscribe(record: SenderRecord) -> str:
    methods = []
    if record.one_click_supported:
        methods.append("one-click")
    if record.unsubscribe_url:
        methods.append("link")
    if record.unsubscribe_mailto:
        methods.append("mailto")
    return ", ".join(methods) if methods else "none"


def parse_selection(raw: str, records: list[SenderRecord]) -> list[int]:
    raw = raw.strip()

    if raw.lower().startswith("min:"):
        threshold = int(raw.split(":", 1)[1])
        return [i for i, r in enumerate(records) if r.count >= threshold]

    indexes = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            indexes.update(range(int(start_s), int(end_s) + 1))
        else:
            indexes.add(int(part))

    return sorted(i - 1 for i in indexes if 1 <= i <= len(records))


def confirm(prompt: str) -> bool:
    return input(f"{prompt} [y/N] ").strip().lower() == "y"
