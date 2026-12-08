from contextlib import contextmanager
import sqlite3
from pathlib import Path
from typing import Iterator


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
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS notified_deliveries (
                    offer_key TEXT NOT NULL,
                    target_key TEXT NOT NULL,
                    notified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (offer_key, target_key)
                )
                """
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO notified_deliveries
                    (offer_key, target_key, notified_at)
                SELECT offer_key, 'bark:0', notified_at
                FROM notified_offers
                """
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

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

    def has_delivery(self, offer_key: str, target_key: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM notified_deliveries
                WHERE offer_key = ? AND target_key = ?
                """,
                (offer_key, target_key),
            ).fetchone()
        return row is not None

    def mark_delivery(self, offer_key: str, target_key: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO notified_deliveries (offer_key, target_key)
                VALUES (?, ?)
                """,
                (offer_key, target_key),
            )
            if target_key == "bark:0":
                connection.execute(
                    "INSERT OR IGNORE INTO notified_offers (offer_key) VALUES (?)",
                    (offer_key,),
                )
