from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class SenderRecord:
    email: str
    display_name: str
    count: int
    last_received: datetime | None
    sample_subjects: list[str] = field(default_factory=list)
    has_list_unsubscribe: bool = False
    unsubscribe_mailto: str | None = None
    unsubscribe_url: str | None = None
    one_click_supported: bool = False
    message_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "email": self.email,
            "display_name": self.display_name,
            "count": self.count,
            "last_received": self.last_received.isoformat() if self.last_received else None,
            "sample_subjects": self.sample_subjects,
            "has_list_unsubscribe": self.has_list_unsubscribe,
            "unsubscribe_mailto": self.unsubscribe_mailto,
            "unsubscribe_url": self.unsubscribe_url,
            "one_click_supported": self.one_click_supported,
            "message_ids": self.message_ids,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SenderRecord":
        last_received = data.get("last_received")
        return cls(
            email=data["email"],
            display_name=data["display_name"],
            count=data["count"],
            last_received=datetime.fromisoformat(last_received) if last_received else None,
            sample_subjects=data.get("sample_subjects", []),
            has_list_unsubscribe=data.get("has_list_unsubscribe", False),
            unsubscribe_mailto=data.get("unsubscribe_mailto"),
            unsubscribe_url=data.get("unsubscribe_url"),
            one_click_supported=data.get("one_click_supported", False),
            message_ids=data.get("message_ids", []),
        )
