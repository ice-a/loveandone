import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .monitor import CheckResult


def build_snapshot(
    result: CheckResult, generated_at: datetime | None = None
) -> dict[str, Any]:
    timestamp = generated_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        raise ValueError("generated_at must include a timezone")
    return {
        "generated_at": timestamp.astimezone(timezone.utc).isoformat(),
        "offers": [
            {
                "platform": offer.platform,
                "offer_id": offer.offer_id,
                "title": offer.title,
                "url": offer.url,
                "image_url": offer.image_url,
                "starts_at": offer.starts_at.isoformat(),
                "ends_at": offer.ends_at.isoformat() if offer.ends_at else None,
                "claim_mode": "manual",
            }
            for offer in result.offers
        ],
        "errors": list(result.errors),
    }


def write_snapshot(
    path: str | Path, result: CheckResult, generated_at: datetime | None = None
) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    content = json.dumps(
        build_snapshot(result, generated_at), ensure_ascii=False, indent=2
    )
    temporary.write_text(content + "\n", encoding="utf-8")
    temporary.replace(destination)
