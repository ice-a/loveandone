import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from .models import Offer

EPIC_FREE_GAMES_URL = (
    "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
)
STEAM_SEARCH_URL = "https://store.steampowered.com/search/results/"
STEAM_APP_DETAILS_URL = "https://store.steampowered.com/api/appdetails"
_APP_ID_PATTERN = re.compile(r"/apps/([0-9]+)/")
_IMAGE_HOSTS = {
    "cdn1.epicgames.com",
    "cdn2.unrealengine.com",
    "shared.akamai.steamstatic.com",
    "shared.cloudflare.steamstatic.com",
}


class ProviderError(RuntimeError):
    """Raised when a storefront response cannot be trusted or retrieved."""


def _get_json(url: str, timeout: int = 20) -> Any:
    request = Request(
        url,
        headers={"User-Agent": "loveandone/0.1 (+https://github.com/ice-a/loveandone)"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise ProviderError(f"Store request failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise ProviderError("Could not retrieve store data") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProviderError("Store returned invalid JSON") from None


def _parse_datetime(value: Any) -> datetime:
    if not isinstance(value, str):
        raise ProviderError("Store response contains an invalid promotion date")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ProviderError("Store response contains an invalid promotion date") from None
    if parsed.tzinfo is None:
        raise ProviderError("Store response contains a date without a timezone")
    return parsed.astimezone(timezone.utc)


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _safe_image_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or parsed.hostname not in _IMAGE_HOSTS
        or parsed.username
        or parsed.password
    ):
        return None
    return value


def _epic_image_url(game: dict[str, Any]) -> str | None:
    images = game.get("keyImages")
    if not isinstance(images, list):
        return None
    for preferred_type in ("OfferImageWide", "OfferImageTall", "Thumbnail"):
        for image in images:
            if isinstance(image, dict) and image.get("type") == preferred_type:
                safe_url = _safe_image_url(image.get("url"))
                if safe_url:
                    return safe_url
    return None


def _epic_product_slug(game: dict[str, Any]) -> str | None:
    product_slug = game.get("productSlug")
    if isinstance(product_slug, str) and product_slug:
        return product_slug.split("/", 1)[0]
    for mapping_group in (game.get("catalogNs"), {"mappings": game.get("offerMappings")}):
        if not isinstance(mapping_group, dict):
            continue
        mappings = mapping_group.get("mappings")
        for mapping in _as_list(mappings):
            if (
                isinstance(mapping, dict)
                and mapping.get("pageType") == "productHome"
                and isinstance(mapping.get("pageSlug"), str)
                and mapping["pageSlug"]
            ):
                return mapping["pageSlug"]
    url_slug = game.get("urlSlug")
    return url_slug if isinstance(url_slug, str) and url_slug else None


def parse_epic_offers(
    payload: Any, now: datetime | None = None
) -> list[Offer]:
    """Return currently claimable base games from Epic's storefront data."""
    try:
        elements = payload["data"]["Catalog"]["searchStore"]["elements"]
    except (TypeError, KeyError):
        raise ProviderError("Epic response is missing its game catalog") from None
    if not isinstance(elements, list):
        raise ProviderError("Epic response has an invalid game catalog")

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        raise ValueError("now must include a timezone")
    current_time = current_time.astimezone(timezone.utc)
    offers: list[Offer] = []

    for game in elements:
        if not isinstance(game, dict) or game.get("offerType") != "BASE_GAME":
            continue
        if game.get("isCodeRedemptionOnly") is True:
            continue
        price_data = game.get("price")
        if not isinstance(price_data, dict):
            continue
        price = price_data.get("totalPrice")
        if not isinstance(price, dict):
            continue
        try:
            if int(price["originalPrice"]) <= 0 or int(price["discountPrice"]) != 0:
                continue
        except (KeyError, TypeError, ValueError):
            continue

        game_id = game.get("id")
        title = game.get("title")
        if not isinstance(game_id, str) or not isinstance(title, str):
            continue

        promotions = game.get("promotions") or {}
        groups = _as_list(promotions.get("promotionalOffers"))
        matched_window: tuple[datetime, datetime] | None = None
        for group in groups:
            if not isinstance(group, dict):
                continue
            for promotion in _as_list(group.get("promotionalOffers")):
                if not isinstance(promotion, dict):
                    continue
                setting = promotion.get("discountSetting")
                discount = setting.get("discountPercentage") if isinstance(setting, dict) else None
                if isinstance(discount, bool) or discount != 0:
                    continue
                starts_at = _parse_datetime(promotion.get("startDate"))
                ends_at = _parse_datetime(promotion.get("endDate"))
                if starts_at <= current_time < ends_at:
                    matched_window = (starts_at, ends_at)
                    break
            if matched_window:
                break
        if not matched_window:
            continue

        slug = _epic_product_slug(game)
        if not slug:
            continue
        starts_at, ends_at = matched_window
        offers.append(
            Offer(
                platform="Epic",
                offer_id=game_id,
                title=title,
                url=f"https://store.epicgames.com/p/{slug}",
                starts_at=starts_at,
                ends_at=ends_at,
                image_url=_epic_image_url(game),
            )
        )
    return offers


def fetch_epic_offers(
    country: str = "US", locale: str = "en-US"
) -> list[Offer]:
    query = urlencode(
        {"locale": locale, "country": country, "allowCountries": country}
    )
    return parse_epic_offers(_get_json(f"{EPIC_FREE_GAMES_URL}?{query}"))


def parse_steam_search_results(payload: Any) -> list[tuple[str, str]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ProviderError("Steam response is missing its search results")
    candidates: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in payload["items"]:
        if not isinstance(item, dict):
            continue
        logo = item.get("logo")
        title = item.get("name")
        match = _APP_ID_PATTERN.search(logo) if isinstance(logo, str) else None
        if not match or not isinstance(title, str):
            continue
        app_id = match.group(1)
        if app_id not in seen:
            seen.add(app_id)
            candidates.append((app_id, title))
    return candidates


def parse_steam_app_offer(
    app_id: str, payload: Any, now: datetime | None = None
) -> Offer | None:
    if not isinstance(payload, dict):
        raise ProviderError(f"Steam returned invalid product details for app {app_id}")
    result = payload.get(app_id)
    if not isinstance(result, dict):
        raise ProviderError(f"Steam omitted product details for app {app_id}")
    if result.get("success") is not True:
        raise ProviderError(f"Steam could not validate app {app_id}")
    data = result.get("data")
    if not isinstance(data, dict):
        raise ProviderError(f"Steam returned invalid product details for app {app_id}")
    if data.get("type") != "game" or data.get("is_free") is True:
        return None

    price = data.get("price_overview")
    if not isinstance(price, dict):
        raise ProviderError(f"Steam omitted price details for app {app_id}")
    try:
        original_price = int(price["initial"])
        final_price = int(price["final"])
        discount_percent = int(price["discount_percent"])
    except (KeyError, TypeError, ValueError):
        raise ProviderError(f"Steam returned invalid price details for app {app_id}") from None
    if original_price <= 0 or final_price != 0 or discount_percent != 100:
        return None

    title = data.get("name")
    if not isinstance(title, str) or not title:
        raise ProviderError(f"Steam omitted the name for app {app_id}")
    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        raise ValueError("now must include a timezone")
    return Offer(
        platform="Steam",
        offer_id=app_id,
        title=title,
        url=f"https://store.steampowered.com/app/{app_id}/",
        starts_at=current_time.astimezone(timezone.utc),
        ends_at=None,
        image_url=_safe_image_url(data.get("header_image")),
    )


def fetch_steam_offers(
    country: str = "US", language: str = "english"
) -> list[Offer]:
    """Read Steam's storefront search and validate each candidate's current price."""
    query = urlencode(
        {
            "query": "",
            "maxprice": "free",
            "specials": "1",
            "json": "1",
            "cc": country,
            "l": language,
            "count": "100",
        }
    )
    results = _get_json(f"{STEAM_SEARCH_URL}?{query}")
    candidates = parse_steam_search_results(results)
    offers: list[Offer] = []
    for app_id, _ in candidates:
        details_query = urlencode({"appids": app_id, "cc": country, "l": language})
        details = _get_json(f"{STEAM_APP_DETAILS_URL}?{details_query}")
        offer = parse_steam_app_offer(app_id, details)
        if offer is not None:
            offers.append(offer)
    return offers
