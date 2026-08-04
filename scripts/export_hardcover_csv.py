#!/usr/bin/env python3
"""Build a Hardcover custom-CSV import file from a Goodreads shelf.

Scrapes the authenticated review-list HTML (the only place that exposes reading
start/finish dates) and reads every field Hardcover matches on -- title, author,
ISBN 10/13, rating, pages, and per-session start/finish dates -- straight from
that HTML. This avoids the anti-bot throttling (HTTP 202) on individual book
pages. Output matches Hardcover's "Custom CSV Import Format":
https://hardcover.app/pages/custom-csv-import-format
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import OrderedDict
from pathlib import Path

from selectolax.parser import HTMLParser, Node

from goodreads_tools.auth.session import SESSION_PATH, load_session
from goodreads_tools.http_client import GoodreadsClient
from goodreads_tools.public.review_list import parse_review_list_html

# Full Hardcover header set, in order. All headers are required to be present.
HARDCOVER_HEADERS = [
    "Title",
    "Author",
    "Series",
    "Status",
    "Privacy",
    "Hardcover Book ID",
    "Hardcover Edition ID",
    "ISBN 10",
    "ISBN 13",
    "ASIN",
    "Media",
    "Country Code",
    "Language Code",
    "Binding",
    "Pages",
    "Duration in Seconds",
    "Publish Date",
    "Publisher",
    "Genres",
    "Moods",
    "Tags",
    "Content Warnings",
    "Lists",
    "Date Added",
    "Date Started",
    "Date Finished",
    "Rating",
    "Review",
    "Review Contains Spoilers",
    "Sponsored Review",
    "Review Date",
    "Review URL",
    "Review Media URL",
    "Private Notes",
    "Owned",
    "Compilation",
    "Review Slate",
]

_SHELF_STATUS = {
    "read": "Read",
    "currently-reading": "Currently Reading",
    "to-read": "Want to Read",
}

# Goodreads titles append the series as "(Series Name, #3)" with no leading space.
_SERIES_RE = re.compile(r"^(?P<title>.*?)\s*\((?P<series>[^()]*#[^()]*)\)\s*$")
_BOOK_ID_RE = re.compile(r"/book/show/(\d+)")
_MAX_PAGES = 50


def _split_title_series(raw_title: str) -> tuple[str, str]:
    match = _SERIES_RE.match(raw_title)
    if not match:
        return raw_title.strip(), ""
    title = match.group("title").strip()
    series_raw = match.group("series").strip()
    # "Sherlock Holmes, #4" -> "Sherlock Holmes (#4)"
    name, _, position = series_raw.partition("#")
    name = name.rstrip(", ").strip()
    position = position.strip()
    series = f"{name} (#{position})" if position else name
    return title, series


def _flip_author(name: str) -> str:
    """'Doyle, Arthur Conan' -> 'Arthur Conan Doyle'."""
    name = name.strip()
    if "," not in name:
        return name
    last, _, rest = name.partition(",")
    return f"{rest.strip()} {last.strip()}".strip()


def _cell_value(row: Node, field: str) -> str:
    cell = row.css_first(f"td.field.{field} div.value")
    return cell.text(strip=True) if cell else ""


def _parse_rating(row: Node) -> str:
    stars = row.css_first("td.field.rating div.stars")
    if stars is None:
        return ""
    try:
        value = float(stars.attributes.get("data-rating") or "")
    except ValueError:
        return ""
    return f"{value:g}" if value > 0 else ""


def _parse_status(row: Node) -> str:
    """Read the row's exclusive shelf (shown as a `?shelf=read` link) as a status."""
    for link in row.css("td.field.shelves div.value a"):
        match = re.search(r"[?&]shelf=([a-z-]+)", link.attributes.get("href") or "")
        if match and match.group(1) in _SHELF_STATUS:
            return _SHELF_STATUS[match.group(1)]
    return ""


def _parse_page_metadata(html: str) -> dict[str, dict[str, str]]:
    parser = HTMLParser(html)
    meta: dict[str, dict[str, str]] = {}
    for row in parser.css("tr.bookalike"):
        title_a = row.css_first("td.field.title a")
        match = _BOOK_ID_RE.search(title_a.attributes.get("href") or "") if title_a else None
        if not match:
            continue
        author_a = row.css_first("td.field.author div.value a")
        meta[match.group(1)] = {
            "author": _flip_author(author_a.text(strip=True)) if author_a else "",
            "isbn10": _cell_value(row, "isbn"),
            "isbn13": _cell_value(row, "isbn13"),
            "rating": _parse_rating(row),
            "status": _parse_status(row),
        }
    return meta


def _fetch_pages(user: str, shelf: str, client: GoodreadsClient) -> list[str]:
    pages: list[str] = []
    for page in range(1, _MAX_PAGES + 1):
        html = client.get_text(
            f"/review/list/{user}",
            params={"shelf": shelf, "sort": "date_read", "order": "d", "page": page},
        )
        if not HTMLParser(html).css_first("tr.bookalike"):
            break
        pages.append(html)
    return pages


def build_rows(pages: list[str], shelf: str) -> list[dict[str, str]]:
    grouped: OrderedDict[str, dict] = OrderedDict()
    metadata: dict[str, dict[str, str]] = {}
    # For a single exclusive shelf every book shares one status; `all` mixes
    # shelves, so fall back to each row's own shelf (stored in metadata).
    fixed_status = _SHELF_STATUS.get(shelf) if shelf != "all" else None

    for html in pages:
        metadata.update(_parse_page_metadata(html))
        for entry in parse_review_list_html(html, shelf=shelf):
            key = entry.book_id or entry.title
            bucket = grouped.setdefault(
                key,
                {
                    "title": entry.title,
                    "book_id": entry.book_id,
                    "pages": entry.pages,
                    "sessions": [],
                },
            )
            bucket["sessions"].append((entry.started_at, entry.finished_at))
            if bucket["pages"] is None and entry.pages is not None:
                bucket["pages"] = entry.pages

    rows: list[dict[str, str]] = []
    for bucket in grouped.values():
        meta = metadata.get(bucket["book_id"], {})
        sessions = sorted(bucket["sessions"], key=lambda s: (s[1] or s[0] or ""))
        starts = [s[0] or "" for s in sessions]
        finishes = [s[1] or "" for s in sessions]
        title, series = _split_title_series(bucket["title"])

        row = {header: "" for header in HARDCOVER_HEADERS}
        row["Title"] = title
        row["Author"] = meta.get("author", "")
        row["Series"] = series
        row["Status"] = fixed_status or meta.get("status") or "Read"
        row["ISBN 10"] = meta.get("isbn10", "")
        row["ISBN 13"] = meta.get("isbn13", "")
        row["Pages"] = str(bucket["pages"]) if bucket["pages"] else ""
        row["Date Started"] = ",".join(starts) if any(starts) else ""
        row["Date Finished"] = ",".join(finishes) if any(finishes) else ""
        row["Rating"] = meta.get("rating", "")
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", required=True, help="Goodreads user id.")
    parser.add_argument("--shelf", default="read")
    parser.add_argument("--output", type=Path, default=Path("hardcover.csv"))
    parser.add_argument(
        "--session-path",
        type=Path,
        default=SESSION_PATH,
        help="Auth session file (from `goodreads-tools auth login`).",
    )
    args = parser.parse_args()

    if not args.session_path.exists():
        parser.error(f"No session at {args.session_path}. Run `goodreads-tools auth login` first.")

    cookies = load_session(args.session_path).cookies
    client = GoodreadsClient(cookies=cookies)
    try:
        pages = _fetch_pages(args.user, args.shelf, client)
        rows = build_rows(pages, args.shelf)
    finally:
        client.close()

    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HARDCOVER_HEADERS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} books to {args.output}")


if __name__ == "__main__":
    main()
