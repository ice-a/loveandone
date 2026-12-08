from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Offer:
    platform: str
    offer_id: str
    title: str
    url: str
    starts_at: datetime
    ends_at: datetime | None
    image_url: str | None = None

    @property
    def key(self) -> str:
        if self.ends_at is None:
            return f"{self.platform}:{self.offer_id}"
        start = self.starts_at.isoformat()
        end = self.ends_at.isoformat()
        return f"{self.platform}:{self.offer_id}:{start}:{end}"

    @property
    def end_text(self) -> str:
        if self.ends_at is None:
            return "请尽快前往商店查看活动截止时间"
        return self.ends_at.astimezone().strftime("%Y-%m-%d %H:%M %Z")
