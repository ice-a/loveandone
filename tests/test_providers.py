import unittest
from datetime import datetime, timezone

from loveandone.providers import (
    ProviderError,
    parse_epic_offers,
    parse_steam_app_offer,
    parse_steam_search_results,
)


class EpicProviderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 12, 8, 18, tzinfo=timezone.utc)

    def test_only_active_zero_price_base_game_is_included(self) -> None:
        payload = {
            "data": {
                "Catalog": {
                    "searchStore": {
                        "elements": [
                            {
                                "id": "active",
                                "title": "Limited Free Game",
                                "offerType": "BASE_GAME",
                                "isCodeRedemptionOnly": False,
                                "productSlug": "limited-free-game/home",
                                "keyImages": [
                                    {
                                        "type": "OfferImageWide",
                                        "url": "https://cdn1.epicgames.com/game/cover.jpg",
                                    }
                                ],
                                "price": {
                                    "totalPrice": {
                                        "originalPrice": 1999,
                                        "discountPrice": 0,
                                    }
                                },
                                "promotions": {
                                    "promotionalOffers": [
                                        {
                                            "promotionalOffers": [
                                                {
                                                    "startDate": "2026-12-01T00:00:00Z",
                                                    "endDate": "2026-12-10T00:00:00Z",
                                                    "discountSetting": {
                                                        "discountPercentage": 0
                                                    },
                                                }
                                            ]
                                        }
                                    ]
                                },
                            },
                            {
                                "id": "discount",
                                "title": "Discounted",
                                "offerType": "BASE_GAME",
                                "price": {
                                    "totalPrice": {
                                        "originalPrice": 1999,
                                        "discountPrice": 999,
                                    }
                                },
                                "promotions": {
                                    "promotionalOffers": [
                                        {
                                            "promotionalOffers": [
                                                {
                                                    "startDate": "2026-12-01T00:00:00Z",
                                                    "endDate": "2026-12-10T00:00:00Z",
                                                    "discountSetting": {
                                                        "discountPercentage": 50
                                                    },
                                                }
                                            ]
                                        }
                                    ]
                                },
                            },
                            {
                                "id": "expired",
                                "title": "Expired",
                                "offerType": "BASE_GAME",
                                "price": {
                                    "totalPrice": {
                                        "originalPrice": 1999,
                                        "discountPrice": 0,
                                    }
                                },
                                "promotions": {
                                    "promotionalOffers": [
                                        {
                                            "promotionalOffers": [
                                                {
                                                    "startDate": "2026-12-01T00:00:00Z",
                                                    "endDate": "2026-12-05T00:00:00Z",
                                                    "discountSetting": {
                                                        "discountPercentage": 0
                                                    },
                                                }
                                            ]
                                        }
                                    ]
                                },
                            },
                            {
                                "id": "permanent-free",
                                "title": "Already free",
                                "offerType": "BASE_GAME",
                                "price": {
                                    "totalPrice": {
                                        "originalPrice": 0,
                                        "discountPrice": 0,
                                    }
                                },
                            },
                        ]
                    }
                }
            }
        }

        offers = parse_epic_offers(payload, self.now)

        self.assertEqual([offer.offer_id for offer in offers], ["active"])
        self.assertEqual(offers[0].url, "https://store.epicgames.com/p/limited-free-game")
        self.assertEqual(
            offers[0].image_url,
            "https://cdn1.epicgames.com/game/cover.jpg",
        )

    def test_rejects_malformed_catalog(self) -> None:
        with self.assertRaises(ProviderError):
            parse_epic_offers({})


class SteamProviderTests(unittest.TestCase):
    def test_extracts_unique_app_ids_from_search_results(self) -> None:
        results = {
            "items": [
                {
                    "name": "Game",
                    "logo": "https://cdn.example/steam/apps/123/header.jpg",
                },
                {
                    "name": "Game again",
                    "logo": "https://cdn.example/steam/apps/123/header.jpg",
                },
            ]
        }
        self.assertEqual(parse_steam_search_results(results), [("123", "Game")])

    def test_includes_only_temporary_paid_game_discounted_to_zero(self) -> None:
        now = datetime(2026, 12, 8, 18, tzinfo=timezone.utc)
        paid_free = {
            "123": {
                "success": True,
                "data": {
                    "type": "game",
                    "name": "Free for a limited time",
                    "is_free": False,
                    "header_image": "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/123/header.jpg",
                    "price_overview": {
                        "initial": 1999,
                        "final": 0,
                        "discount_percent": 100,
                    },
                },
            }
        }
        offer = parse_steam_app_offer("123", paid_free, now)
        self.assertIsNotNone(offer)
        self.assertEqual(offer.title, "Free for a limited time")
        self.assertIsNone(offer.ends_at)
        self.assertEqual(
            offer.image_url,
            "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/123/header.jpg",
        )
        permanent_free = {
            "123": {
                "success": True,
                "data": {
                    "type": "game",
                    "name": "Free to play",
                    "is_free": True,
                },
            }
        }
        self.assertIsNone(parse_steam_app_offer("123", permanent_free, now))

    def test_rejects_images_from_untrusted_hosts(self) -> None:
        payload = {
            "data": {
                "Catalog": {
                    "searchStore": {
                        "elements": [
                            {
                                "id": "active",
                                "title": "Limited Free Game",
                                "offerType": "BASE_GAME",
                                "productSlug": "limited-free-game",
                                "price": {
                                    "totalPrice": {
                                        "originalPrice": 1999,
                                        "discountPrice": 0,
                                    }
                                },
                                "promotions": {
                                    "promotionalOffers": [
                                        {
                                            "promotionalOffers": [
                                                {
                                                    "startDate": "2026-12-01T00:00:00Z",
                                                    "endDate": "2026-12-10T00:00:00Z",
                                                    "discountSetting": {
                                                        "discountPercentage": 0
                                                    },
                                                }
                                            ]
                                        }
                                    ]
                                },
                                "keyImages": [
                                    {
                                        "type": "OfferImageWide",
                                        "url": "https://[malformed",
                                    },
                                    {
                                        "type": "OfferImageWide",
                                        "url": "https://attacker.example/pixel.jpg",
                                    }
                                ],
                            }
                        ]
                    }
                }
            }
        }

        offers = parse_epic_offers(
            payload,
            datetime(2026, 12, 8, 18, tzinfo=timezone.utc),
        )

        self.assertIsNone(offers[0].image_url)

    def test_rejects_unverifiable_price(self) -> None:
        with self.assertRaises(ProviderError):
            parse_steam_app_offer(
                "123", {"123": {"success": True, "data": {"type": "game"}}}
            )


if __name__ == "__main__":
    unittest.main()
