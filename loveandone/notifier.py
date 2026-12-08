import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from .models import Offer


class NotifierError(RuntimeError):
    """Raised when Bark rejects or cannot deliver a notification."""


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
        body = f"{offer.title}\n截止：{offer.end_text}\n需要手动领取，请在商店确认后加入游戏库。"
        path = "/".join(
            quote(part, safe="")
            for part in (self._token, title, body)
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
