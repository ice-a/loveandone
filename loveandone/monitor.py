from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .models import Offer
from .notifier import DeliveryTarget, NotifierError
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
    targets: Iterable[DeliveryTarget],
    startup_errors: Iterable[str] = (),
) -> CheckResult:
    notified = 0
    offers_found: list[Offer] = []
    errors = list(startup_errors)
    delivery_targets = list(targets)
    for provider in providers:
        try:
            offers = provider.fetch()
        except ProviderError as exc:
            errors.append(f"{provider.name}: {exc}")
            continue

        for offer in offers:
            offers_found.append(offer)
            for target in delivery_targets:
                if store.has_delivery(offer.key, target.key):
                    continue
                try:
                    target.send(offer)
                except NotifierError as exc:
                    errors.append(f"{target.label}: {exc}")
                    continue
                store.mark_delivery(offer.key, target.key)
                notified += 1
    return CheckResult(offers_found, notified, errors)
