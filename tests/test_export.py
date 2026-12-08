import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from loveandone.export import build_snapshot, write_snapshot
from loveandone.models import Offer
from loveandone.monitor import CheckResult


class SnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.offer = Offer(
            platform="Epic",
            offer_id="game-1",
            title="Game",
            url="https://store.epicgames.com/p/game",
            starts_at=datetime(2026, 12, 8, tzinfo=timezone.utc),
            ends_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
            image_url="https://cdn1.epicgames.com/game/cover.jpg",
        )
        self.generated_at = datetime(2026, 12, 8, 18, tzinfo=timezone.utc)

    def test_snapshot_contains_only_public_offer_data(self) -> None:
        result = CheckResult([self.offer], 1, ["Steam: offline"])
        snapshot = build_snapshot(result, self.generated_at)

        self.assertEqual(snapshot["generated_at"], "2026-12-08T18:00:00+00:00")
        self.assertEqual(snapshot["offers"][0]["claim_mode"], "manual")
        self.assertEqual(snapshot["offers"][0]["url"], self.offer.url)
        self.assertEqual(
            snapshot["offers"][0]["image_url"],
            "https://cdn1.epicgames.com/game/cover.jpg",
        )
        self.assertEqual(snapshot["errors"], ["Steam: offline"])
        self.assertNotIn("token", json.dumps(snapshot).lower())
        self.assertNotIn("cookie", json.dumps(snapshot).lower())

    def test_write_snapshot_replaces_file_with_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "data" / "offers.json"
            write_snapshot(path, CheckResult([self.offer], 1, []), self.generated_at)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["offers"][0]["title"], "Game")

    def test_naive_timestamp_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_snapshot(CheckResult([], 0, []), datetime(2026, 12, 8))


if __name__ == "__main__":
    unittest.main()
