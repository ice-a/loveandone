import argparse
import os
import sys
import time
from pathlib import Path

from .export import write_snapshot
from .monitor import Provider, check_once
from .notifier import BarkNotifier
from .providers import fetch_epic_offers, fetch_steam_offers
from .storage import OfferStore


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Monitor temporary free games and send Bark notifications."
    )
    parser.add_argument(
        "--once", action="store_true", help="check the stores once and exit"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=3600,
        help="polling interval in seconds (minimum 900; default: 3600)",
    )
    parser.add_argument(
        "--country",
        default=os.environ.get("STORE_COUNTRY", "US"),
        help="store country code (default: STORE_COUNTRY or US)",
    )
    parser.add_argument(
        "--state",
        default=os.environ.get("LOVEANDONE_STATE_PATH", "data/offers.sqlite3"),
        help="SQLite state file (default: LOVEANDONE_STATE_PATH or data/offers.sqlite3)",
    )
    parser.add_argument(
        "--output-json",
        help="write the current public offers snapshot to this JSON file",
    )
    args = parser.parse_args()
    if args.interval < 900:
        parser.error("--interval must be at least 900 seconds")

    token = os.environ.get("BARK_TOKEN", "").strip()
    if not token:
        parser.error("set BARK_TOKEN in the environment before running")
    try:
        notifier = BarkNotifier(
            token,
            os.environ.get("BARK_SERVER_URL", "https://api.day.app"),
        )
    except ValueError as exc:
        parser.error(str(exc))

    language = os.environ.get("STORE_LANGUAGE", "english")
    providers = [
        Provider(
            "Epic",
            lambda: fetch_epic_offers(
                country=args.country, locale=os.environ.get("EPIC_LOCALE", "en-US")
            ),
        ),
        Provider(
            "Steam",
            lambda: fetch_steam_offers(country=args.country, language=language),
        ),
    ]
    store = OfferStore(Path(args.state))

    while True:
        result = check_once(providers, store, notifier.notify)
        if args.output_json:
            write_snapshot(args.output_json, result)
            print(f"公开促销快照已写入：{args.output_json}")
        print(f"检查完成：新通知 {result.notified_count} 条。")
        for error in result.errors:
            print(f"错误：{error}", file=sys.stderr)
        if args.once:
            return 1 if result.errors else 0
        try:
            time.sleep(args.interval)
        except KeyboardInterrupt:
            print("监控已停止。")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
