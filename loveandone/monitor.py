from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .models import Offer
from .notifier import NotifierError
from .providers import ProviderError
from .storage import OfferStore


@dataclass(frozen=True)
class Provider:
    name: str
    fetch: Callable[[], list[Offer]]


@dataclass(frozen=True)
class CheckResult:
    offers: list[Offer]
    notified_count: int
    errors: list[str]


def check_once(
    providers: Iterable[Provider],
    store: OfferStore,
    notify: Callable[[Offer], None],
) -> CheckResult:
    notified = 0
    offers_found: list[Offer] = []
    errors: list[str] = []
    for provider in providers:
        try:
            offers = provider.fetch()
        except ProviderError as exc:
            errors.append(f"{provider.name}: {exc}")
            continue

        for offer in offers:
            offers_found.append(offer)
            if store.has_seen(offer.key):
                continue
            try:
                notify(offer)
            except NotifierError as exc:
                errors.append(f"Bark: {exc}")
                continue
            store.mark_notified(offer.key)
            notified += 1
    return CheckResult(offers_found, notified, errors)
