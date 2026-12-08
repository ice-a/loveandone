import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.error import HTTPError

from loveandone.models import Offer
from loveandone.notifier import (
    BarkNotifier,
    FeishuNotifier,
    NotifierError,
    build_delivery_targets,
    parse_csv_targets,
)


class FakeResponse:
    status = 200

    def __init__(self, value: dict):
        self._body = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self._body


class NotifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.offer = Offer(
            platform="Epic",
            offer_id="game-1",
            title="Game One",
            url="https://store.epicgames.com/p/game-one",
            starts_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
            ends_at=datetime(2025, 1, 2, tzinfo=timezone.utc),
        )

    def test_bark_posts_to_encoded_url(self) -> None:
        with patch("loveandone.notifier.urlopen", return_value=FakeResponse({"code": 200})) as open_url:
            BarkNotifier("secret token").notify(self.offer)

        request = open_url.call_args.args[0]
        self.assertEqual(request.method, "POST")
        self.assertIn("secret%20token", request.full_url)
        self.assertIn("store.epicgames.com", request.full_url)

    def test_bark_does_not_expose_token_in_http_error(self) -> None:
        token = "private-token"
        with patch(
            "loveandone.notifier.urlopen",
            side_effect=HTTPError(f"https://api.day.app/{token}", 403, "denied", {}, None),
        ):
            with self.assertRaises(NotifierError) as raised:
                BarkNotifier(token).notify(self.offer)

        self.assertNotIn(token, str(raised.exception))

    def test_feishu_posts_expected_text_payload(self) -> None:
        webhook = "https://open.feishu.cn/open-apis/bot/v2/hook/private-key"
        with patch("loveandone.notifier.urlopen", return_value=FakeResponse({"code": 0})) as open_url:
            FeishuNotifier(webhook).notify(self.offer)

        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, webhook)
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.headers["Content-type"], "application/json")
        payload = json.loads(request.data)
        self.assertEqual(payload["msg_type"], "text")
        self.assertIn(self.offer.url, payload["content"]["text"])
        self.assertIn("手动", payload["content"]["text"])

    def test_feishu_does_not_expose_webhook_in_http_error(self) -> None:
        webhook = "https://open.feishu.cn/open-apis/bot/v2/hook/private-key"
        with patch(
            "loveandone.notifier.urlopen",
            side_effect=HTTPError(webhook, 403, "denied", {}, None),
        ):
            with self.assertRaises(NotifierError) as raised:
                FeishuNotifier(webhook).notify(self.offer)

        self.assertNotIn(webhook, str(raised.exception))

    def test_feishu_rejects_non_official_webhook_hosts(self) -> None:
        with self.assertRaises(ValueError):
            FeishuNotifier("https://attacker.example/open-apis/bot/v2/hook/key")

    def test_feishu_requires_success_response_code(self) -> None:
        with patch("loveandone.notifier.urlopen", return_value=FakeResponse({"code": 19001})):
            with self.assertRaisesRegex(NotifierError, "did not confirm"):
                FeishuNotifier(
                    "https://open.feishu.cn/open-apis/bot/v2/hook/key"
                ).notify(self.offer)

    def test_csv_targets_are_trimmed_and_deduplicated(self) -> None:
        self.assertEqual(
            parse_csv_targets(" first , ,second,first,  third "),
            ["first", "second", "third"],
        )
        self.assertEqual(parse_csv_targets(" ,  "), [])

    def test_new_bark_secret_takes_precedence_and_legacy_secret_is_supported(self) -> None:
        targets, errors = build_delivery_targets(
            " first-token , second-token ",
            "legacy-token",
            None,
        )
        self.assertEqual([target.key for target in targets], ["bark:0", "bark:1"])
        self.assertEqual([target.label for target in targets], ["Bark target 1", "Bark target 2"])
        self.assertEqual(errors, [])

        legacy_targets, legacy_errors = build_delivery_targets(
            None,
            " legacy-token ",
            None,
        )
        self.assertEqual([target.key for target in legacy_targets], ["bark:0"])
        self.assertEqual(legacy_errors, [])

    def test_invalid_feishu_target_does_not_disclose_secret_or_block_other_targets(self) -> None:
        secret_url = "https://bad.example/open-apis/bot/v2/hook/super-secret"
        targets, errors = build_delivery_targets(
            None,
            None,
            f"{secret_url},https://open.feishu.cn/open-apis/bot/v2/hook/valid-key",
        )

        self.assertEqual([target.key for target in targets], ["feishu:1"])
        self.assertEqual(errors, ["Feishu target 1: invalid webhook configuration"])
        self.assertNotIn(secret_url, " ".join(errors))


if __name__ == "__main__":
    unittest.main()
