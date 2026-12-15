"""CLI: Playwright-Scrape eines einzelnen URLs → JSON auf stdout."""
from __future__ import annotations

import json
import sys
from pathlib import Path

# PYTHONPATH=backend beim Aufruf via `python3 -m app.scrapers.enrich_worker_cli`
from app.scrapers.enrich_worker import scrape_website_dict


def main() -> None:
    website = sys.argv[1] if len(sys.argv) > 1 else ""
    if not website:
        sys.exit(2)
    try:
        print(json.dumps(scrape_website_dict(website), ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
