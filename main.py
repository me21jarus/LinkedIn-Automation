from __future__ import annotations

import argparse
import json

from app.config import load_settings
from app.pipeline import run_slot
from app.storage import Storage


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Daily Tech News LinkedIn automation")
    parser.add_argument("--slot", required=True, choices=["morning", "evening", "night"])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings()
    storage = Storage(settings.db_path)
    result = run_slot(settings=settings, storage=storage, slot=args.slot)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
