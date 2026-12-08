import sqlite3
from pathlib import Path


class OfferStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS notified_offers (
                    offer_key TEXT PRIMARY KEY,
                    notified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def has_seen(self, offer_key: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM notified_offers WHERE offer_key = ?",
                (offer_key,),
            ).fetchone()
        return row is not None

    def mark_notified(self, offer_key: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO notified_offers (offer_key) VALUES (?)",
                (offer_key,),
            )
