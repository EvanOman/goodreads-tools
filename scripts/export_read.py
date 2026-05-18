#!/usr/bin/env python3
from __future__ import annotations

import argparse
import time
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from goodreads_tools.http_client import GoodreadsClient
from goodreads_tools.models import ShelfItem
from goodreads_tools.public.shelf import parse_shelf_rss

DEFAULT_USER_ID = "27464243"
DEFAULT_SHELF = "read"
DEFAULT_OUTPUT = Path("/home/evan/Documents/Evan_Obsidian/_automations/feeds/goodreads") / "read.md"
PAGE_SIZE = 100
MAX_PAGES = 50
INTER_PAGE_SLEEP_SECONDS = 0.5


def fetch_all_shelf_items(user_id: str, shelf: str) -> list[ShelfItem]:
    items: list[ShelfItem] = []
    client = GoodreadsClient()
    try:
        for page in range(1, MAX_PAGES + 1):
            xml_text = client.get_text(
                f"/review/list_rss/{user_id}",
                params={"shelf": shelf, "page": str(page)},
            )
            page_items = parse_shelf_rss(xml_text)
            if not page_items:
                break
            items.extend(page_items)
            if len(page_items) < PAGE_SIZE:
                break
            time.sleep(INTER_PAGE_SLEEP_SECONDS)
    finally:
        client.close()
    return items


def _escape_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def _format_row(cells: Iterable[str]) -> str:
    return "| " + " | ".join(_escape_cell(cell) for cell in cells) + " |"


def _normalize_date(value: str | None) -> str:
    if not value:
        return ""
    for fmt in (
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S",
        "%a, %d %b %Y",
    ):
        try:
            return datetime.strptime(value.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return value


def build_markdown(user_id: str, shelf: str) -> str:
    items = fetch_all_shelf_items(user_id, shelf)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    shelf_url = f"https://www.goodreads.com/review/list/{user_id}?shelf={shelf}"

    lines: list[str] = []
    lines.append("# Goodreads Read Shelf")
    lines.append("")
    lines.append(f"Last updated: {now}")
    lines.append(f"Source: {shelf_url}")
    lines.append("")
    lines.append(
        _format_row(
            [
                "Title",
                "Author",
                "Pages",
                "Rating",
                "Started",
                "Finished",
                "Link",
            ]
        )
    )
    lines.append(_format_row(["---"] * 7))

    for item in items:
        title = item.title or ""
        author = item.author or ""
        pages = str(item.pages) if item.pages else ""
        rating = str(item.rating) if item.rating else ""
        started = _normalize_date(item.date_started)
        finished = _normalize_date(item.read_at)
        link = item.link or ""
        lines.append(_format_row([title, author, pages, rating, started, finished, link]))

    lines.append("")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Goodreads read shelf to a Markdown table via the public RSS feed."
    )
    parser.add_argument("--user-id", default=DEFAULT_USER_ID)
    parser.add_argument("--shelf", default=DEFAULT_SHELF)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    content = build_markdown(args.user_id, args.shelf)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(content, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
