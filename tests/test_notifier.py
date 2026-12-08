import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from loveandone.models import Offer
from loveandone.notifier import BarkNotifier


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return json.dumps({"code": 200}).encode("utf-8")


class BarkNotifierTests(unittest.TestCase):
    def test_sends_manual_claim_link(self) -> None:
        offer = Offer(
            platform="Steam",
            offer_id="123",
            title="Game",
            url="https://store.steampowered.com/app/123/",
            starts_at=datetime(2026, 12, 8, tzinfo=timezone.utc),
            ends_at=None,
        )
        notifier = BarkNotifier("example-token")
        with patch("loveandone.notifier.urlopen", return_value=FakeResponse()) as send:
            notifier.notify(offer)

        request = send.call_args.args[0]
        self.assertIn("example-token", request.full_url)
        self.assertIn("https%3A%2F%2Fstore.steampowered.com%2Fapp%2F123%2F", request.full_url)
        self.assertEqual(request.method, "POST")

    def test_rejects_non_https_server_url(self) -> None:
        with self.assertRaises(ValueError):
            BarkNotifier("example-token", "http://bark.example")


if __name__ == "__main__":
    unittest.main()
