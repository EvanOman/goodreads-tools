#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from goodreads_tools.public.shelf import get_shelf_items

DEFAULT_USER_ID = "27464243"
DEFAULT_SHELF = "currently-reading"
DEFAULT_OUTPUT = (
    Path("/home/evan/Documents/Evan_Obsidian/_automations/feeds/goodreads") / "currently-reading.md"
)


def _escape_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def _format_row(cells: Iterable[str]) -> str:
    return "| " + " | ".join(_escape_cell(cell) for cell in cells) + " |"


def build_markdown(user_id: str, shelf: str) -> str:
    items = get_shelf_items(user_id, shelf)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    shelf_url = f"https://www.goodreads.com/review/list/{user_id}?shelf={shelf}"

    lines: list[str] = []
    lines.append("# Goodreads Currently Reading")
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
                "Added",
                "Link",
            ]
        )
    )
    lines.append(_format_row(["---"] * 7))

    for item in items:
        title = item.title or ""
        author = item.author or ""
        pages = str(item.pages) if item.pages is not None else ""
        rating = str(item.rating) if item.rating is not None else ""
        started = item.date_started or ""
        added = item.date_added or ""
        link = item.link or ""
        lines.append(
            _format_row(
                [
                    title,
                    author,
                    pages,
                    rating,
                    started,
                    added,
                    link,
                ]
            )
        )

    lines.append("")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Goodreads shelf to a Markdown table.")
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
