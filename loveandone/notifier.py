import json
from collections.abc import Callable
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from .models import Offer

_FEISHU_HOSTS = {"open.feishu.cn", "open.larksuite.com"}


class NotifierError(RuntimeError):
    """Raised when a notification destination rejects or cannot deliver a message."""


@dataclass(frozen=True)
class DeliveryTarget:
    key: str
    label: str
    send: Callable[[Offer], None]


def parse_csv_targets(value: str | None) -> list[str]:
    if not value:
        return []
    targets: list[str] = []
    seen: set[str] = set()
    for item in value.split(","):
        target = item.strip()
        if target and target not in seen:
            targets.append(target)
            seen.add(target)
    return targets


def build_delivery_targets(
    bark_tokens: str | None,
    legacy_bark_token: str | None,
    feishu_webhooks: str | None,
    bark_server_url: str = "https://api.day.app",
) -> tuple[list[DeliveryTarget], list[str]]:
    targets: list[DeliveryTarget] = []
    configuration_errors: list[str] = []

    parsed_bark_tokens = parse_csv_targets(bark_tokens)
    if not parsed_bark_tokens and legacy_bark_token and legacy_bark_token.strip():
        parsed_bark_tokens = [legacy_bark_token.strip()]

    for index, token in enumerate(parsed_bark_tokens):
        try:
            notifier = BarkNotifier(token, bark_server_url)
        except ValueError:
            configuration_errors.append(f"Bark target {index + 1}: invalid configuration")
            continue
        targets.append(
            DeliveryTarget(
                key=f"bark:{index}",
                label=f"Bark target {index + 1}",
                send=notifier.notify,
            )
        )

    for index, webhook in enumerate(parse_csv_targets(feishu_webhooks)):
        try:
            notifier = FeishuNotifier(webhook)
        except ValueError:
            configuration_errors.append(
                f"Feishu target {index + 1}: invalid webhook configuration"
            )
            continue
        targets.append(
            DeliveryTarget(
                key=f"feishu:{index}",
                label=f"Feishu target {index + 1}",
                send=notifier.notify,
            )
        )

    return targets, configuration_errors


class BarkNotifier:
    def __init__(self, token: str, server_url: str = "https://api.day.app"):
        if not token.strip():
            raise ValueError("Bark token must not be empty")
        parsed = urlsplit(server_url)
        if (
            parsed.scheme != "https"
            or not parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Bark server URL must use HTTPS")
        self._token = token.strip()
        self._server_url = server_url.rstrip("/")

    def notify(self, offer: Offer) -> None:
        title = f"{offer.platform} 限时免费"
        body = (
            f"{offer.title}\n截止：{offer.end_text}\n"
            "需要手动前往商店确认并领取。"
        )
        path = "/".join(
            quote(part, safe="") for part in (self._token, title, body)
        )
        query = urlencode({"url": offer.url, "group": "LoveAndOne"})
        request = Request(
            f"{self._server_url}/{path}?{query}",
            method="POST",
            headers={"Content-Length": "0"},
        )
        try:
            with urlopen(request, timeout=20) as response:
                status = response.status
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise NotifierError(f"Bark request failed with HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError):
            raise NotifierError("Could not deliver the Bark notification") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise NotifierError("Bark returned an invalid response") from None

        if status < 200 or status >= 300:
            raise NotifierError(f"Bark request failed with HTTP {status}")
        if not isinstance(result, dict) or result.get("code") != 200:
            raise NotifierError("Bark did not confirm notification delivery")


class FeishuNotifier:
    def __init__(self, webhook_url: str):
        parsed = urlsplit(webhook_url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in _FEISHU_HOSTS
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or not parsed.path.startswith("/open-apis/bot/v2/hook/")
            or not parsed.path.removeprefix("/open-apis/bot/v2/hook/")
        ):
            raise ValueError("Feishu webhook must be a supported HTTPS bot URL")
        self._webhook_url = webhook_url

    def notify(self, offer: Offer) -> None:
        text = (
            f"【{offer.platform} 限时免费】{offer.title}\n"
            f"活动截止：{offer.end_text}\n"
            "请打开商店手动确认并领取：\n"
            f"{offer.url}"
        )
        body = json.dumps(
            {"msg_type": "text", "content": {"text": text}},
            ensure_ascii=False,
        ).encode("utf-8")
        request = Request(
            self._webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=20) as response:
                status = response.status
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise NotifierError(
                f"Feishu request failed with HTTP {exc.code}"
            ) from None
        except (URLError, TimeoutError, OSError):
            raise NotifierError("Could not deliver the Feishu notification") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise NotifierError("Feishu returned an invalid response") from None

        if status < 200 or status >= 300:
            raise NotifierError(f"Feishu request failed with HTTP {status}")
        if not isinstance(result, dict):
            raise NotifierError("Feishu returned an invalid response")
        code = result.get("code")
        if isinstance(code, bool) or code != 0:
            raise NotifierError("Feishu did not confirm notification delivery")
