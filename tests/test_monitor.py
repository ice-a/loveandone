import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from loveandone.models import Offer
from loveandone.monitor import Provider, check_once
from loveandone.notifier import NotifierError
from loveandone.providers import ProviderError
from loveandone.storage import OfferStore


class MonitorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.offer = Offer(
            platform="Epic",
            offer_id="game-1",
            title="Game",
            url="https://store.epicgames.com/p/game",
            starts_at=datetime(2026, 12, 8, tzinfo=timezone.utc),
            ends_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
        )
        self.tempdir = tempfile.TemporaryDirectory()
        self.store = OfferStore(Path(self.tempdir.name) / "state.sqlite3")

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_notifies_once_and_persists_deduplication(self) -> None:
        sent: list[Offer] = []
        provider = Provider("Epic", lambda: [self.offer])

        first = check_once([provider], self.store, sent.append)
        second = check_once([provider], self.store, sent.append)

        self.assertEqual((first.notified_count, first.errors), (1, []))
        self.assertEqual((second.notified_count, second.errors), (0, []))
        self.assertEqual(first.offers, [self.offer])
        self.assertEqual(sent, [self.offer])

    def test_steam_offer_without_end_date_has_a_stable_deduplication_key(self) -> None:
        first = Offer(
            platform="Steam",
            offer_id="123",
            title="Game",
            url="https://store.steampowered.com/app/123/",
            starts_at=datetime(2026, 12, 8, 10, tzinfo=timezone.utc),
            ends_at=None,
        )
        later = Offer(
            platform="Steam",
            offer_id="123",
            title="Game",
            url="https://store.steampowered.com/app/123/",
            starts_at=datetime(2026, 12, 8, 11, tzinfo=timezone.utc),
            ends_at=None,
        )
        self.assertEqual(first.key, later.key)

    def test_provider_and_notification_failures_are_reported(self) -> None:
        def fail_provider() -> list[Offer]:
            raise ProviderError("offline")

        failing_provider = Provider("Steam", fail_provider)
        provider_result = check_once([failing_provider], self.store, lambda offer: None)
        self.assertEqual(
            (provider_result.notified_count, provider_result.errors),
            (0, ["Steam: offline"]),
        )

        def fail_notification(offer: Offer) -> None:
            raise NotifierError("offline")

        notification_result = check_once(
            [Provider("Epic", lambda: [self.offer])], self.store, fail_notification
        )
        self.assertEqual(
            (notification_result.notified_count, notification_result.errors),
            (0, ["Bark: offline"]),
        )
        self.assertFalse(self.store.has_seen(self.offer.key))


if __name__ == "__main__":
    unittest.main()
