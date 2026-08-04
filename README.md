## Goodreads Tools (unofficial)

A pragmatic, scriptable CLI that turns your Goodreads shelves into dashboard-ready data. It exports clean JSONL for your reading timeline (including rereads), estimates pages per day, and renders a text-based bar chart you can use in a terminal or CI logs.

### What it does

- Export your reading timeline with start/end dates and page counts.
- Generate pages-per-day charts from that timeline (even with overlapping reads).
- Pull book metadata and public shelf data without needing API keys.
- Keep everything scriptable with JSON/CSV output.

### How it works

- Public data comes from Goodreads RSS feeds and book pages.
- For read-start/end dates, the CLI scrapes the public review list HTML (the `read` shelf exposes those fields).
- Page counts come from RSS when available and fall back to book pages if needed.
- Auth helpers exist for future write operations, but are not required for read-only features.

### Sample: last 10 finished books (read shelf)

| Title | Started | Finished | Pages | Book ID |
| --- | --- | --- | --- | --- |
| A Christmas Carol | 2025-12-22 | 2025-12-30 | 184 | 5326 |
| A Philosophy of Software Design | 2025-08-01 | 2025-12-30 | 184 | 58665335 |
| The Wright Brothers | 2025-10-13 | 2025-10-14 | 320 | 22609391 |
| The Secret of Our Success: How Culture Is Driving Human Evolution, Domesticating Our Species, and Making Us Smarter | 2025-09-15 | 2025-10-10 | 456 | 25761655 |
| Kill It with Fire: Manage Aging Computer Systems | 2025-09-27 | 2025-10-07 | 248 | 54716655 |
| The Almanack of Naval Ravikant: A Guide to Wealth and Happiness | 2025-09-25 | 2025-10-05 | 244 | 54898389 |
| The Thinking Machine: Jensen Huang, Nvidia, and the World's Most Coveted Microchip | 2025-09-05 | 2025-09-12 | 272 | 211399783 |
| Influence: The Psychology of Persuasion | 2025-07-30 | 2025-09-06 | 320 | 28815 |
| Think Again: The Power of Knowing What You Don't Know | 2025-06-12 | 2025-07-22 | 307 | 55539565 |
| Getting Naked: A Business Fable about Shedding the Three Fears That Sabotage Client Loyalty | 2025-07-01 | 2025-07-07 | 240 | 7717531 |

More sample outputs live in `samples/README.md`.

### Quick start

```bash
# search titles
uv run goodreads-tools public search "Dune" -n 5

# export a reading timeline as JSONL
uv run goodreads-tools public shelf timeline --user <user-id> --shelf read --source html --format jsonl

# HTML scraping is concurrent by default; use --concurrency 1 to opt out
uv run goodreads-tools public shelf timeline --user <user-id> --shelf read --source html --format jsonl --concurrency 1

# render a pages/day chart for a date range
uv run goodreads-tools public shelf chart --user <user-id> --shelf read --source html --from 2023-01-01 --to 2025-12-30 --bin-days 14
```

### Full export workflow (Goodreads → Hardcover)

Recipe for pulling your history (with start dates) and building a
[Hardcover](https://hardcover.app) custom-CSV import file. These are two
independent exports that both reuse the same login session — run either one
on its own, or both.

```bash
# 0. one-time: enter the project + install deps
cd goodreads-tools
uv sync

# 1. one-time: log in (imports browser cookies; Firefox incl. MSIX Store install)
uv run goodreads-tools auth login --browser firefox
uv run goodreads-tools auth whoami          # sanity check
```

Optional: export your reading history with start dates (JSONL), e.g. for the
pages/day chart. `--source html` requires the saved session and works best
with `--concurrency 1`:

```bash
uv run goodreads-tools public shelf timeline --user <user-id> --shelf read \
  --source html --format jsonl --resolve-pages --concurrency 1 --output history.jsonl
```

Build the Hardcover-ready CSV (title, author, ISBN, rating, start/finish
dates) — this fetches its own data directly and does not depend on the
command above:

```bash
uv run python scripts/export_hardcover_csv.py --user <user-id> --shelf read --output hardcover.csv
```

The `scripts/export_hardcover_csv.py` `--shelf` option accepts any exclusive
Goodreads shelf, plus `all` to export your entire library in one file (each book
keeps its own status):

```bash
# everything in one file: Read / Currently Reading / Want to Read
uv run python scripts/export_hardcover_csv.py --user <user-id> --shelf all --output hardcover_all.csv

# or one file per shelf
uv run python scripts/export_hardcover_csv.py --user <user-id> --shelf read               --output hardcover_read.csv
uv run python scripts/export_hardcover_csv.py --user <user-id> --shelf currently-reading  --output hardcover_currently_reading.csv
uv run python scripts/export_hardcover_csv.py --user <user-id> --shelf to-read            --output hardcover_to_read.csv
```

Notes:

- Both the timeline command and the export script read the saved auth session automatically; run `auth login` first.
- ISBNs are best-effort — some Goodreads editions have none. Hardcover falls back to matching on title + author, so those books still import.

### Development

```bash
# create / activate the project environment
uv sync

# run the dev CLI
uv run goodreads-tools

# run via uvx (local)
uvx --from . goodreads-tools --help

# run via uvx (git)
uvx --from git+https://github.com/EvanOman/goodreads-tools goodreads-tools --help

# run unit tests
uv run pytest

# run live tests (network)
GOODREADS_LIVE=1 uv run pytest -m live

# justfile helpers (lint/type/test)
just lint
just type
just test
```

### Releases

Releases use release-please with conventional-commit PR titles. It maintains a single
release PR on `master`; when you merge that PR, it creates the tag and GitHub Release.
The PyPI publish job runs on the GitHub Release (best-effort until OIDC is configured).
See `docs/RELEASE.md` for the full flow and examples.

The project targets Python 3.13 (via `.python-version`). Use `uv` for dependency management and execution.
