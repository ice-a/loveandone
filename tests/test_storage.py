import sqlite3
import tempfile
import unittest
from pathlib import Path

from loveandone.storage import OfferStore


class OfferStoreTests(unittest.TestCase):
    def test_migrates_legacy_bark_deduplication_records(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "offers.sqlite3"
            connection = sqlite3.connect(path)
            try:
                connection.execute(
                    """
                    CREATE TABLE notified_offers (
                        offer_key TEXT PRIMARY KEY,
                        notified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                connection.execute(
                    "INSERT INTO notified_offers (offer_key) VALUES (?)",
                    ("Epic:previously-sent",),
                )
                connection.commit()
            finally:
                connection.close()

            store = OfferStore(path)

            self.assertTrue(
                store.has_delivery("Epic:previously-sent", "bark:0")
            )
            self.assertFalse(
                store.has_delivery("Epic:previously-sent", "feishu:0")
            )

    def test_delivery_is_deduplicated_per_target(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = OfferStore(Path(temp_dir) / "offers.sqlite3")

            store.mark_delivery("Epic:offer", "bark:0")

            self.assertTrue(store.has_delivery("Epic:offer", "bark:0"))
            self.assertTrue(store.has_seen("Epic:offer"))
            self.assertFalse(store.has_delivery("Epic:offer", "feishu:0"))


if __name__ == "__main__":
    unittest.main()
