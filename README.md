# mkrss

[![CI](https://github.com/fenneh/mkrss/actions/workflows/ci.yml/badge.svg)](https://github.com/fenneh/mkrss/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-blue)](https://github.com/fenneh/mkrss/blob/main/LICENSE)

Self-hosted RSS generator for websites that don't bother publishing a feed. Point it at a page, write an extraction rule, and subscribe to `/feeds/{slug}.xml` in your reader.

State lives in a single SQLite file, with FastAPI, selectolax, feedgen, APScheduler, and HTMX doing the work, plus optional Playwright Chromium for JS-rendered pages.

## Running locally

```bash
uv sync
uv run playwright install chromium  # only needed if you use browser mode

export EDITOR_PASSWORD=test
export SESSION_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
export BASE_URL=http://localhost:8000
export DB_PATH=data/mkrss.sqlite3

uv run python scripts/seed.py       # optional: seeds the AISI Blog example feed
uv run uvicorn mkrss.main:app --reload
```

Open <http://localhost:8000>, sign in with `test`, open the seeded feed, and click **test extraction** to tweak selectors against a live preview of the first three items before saving.

## How it works

Feeds support two extraction modes. CSS mode takes an item container selector and a table of named fields, each with an optional HTML attribute and transform (`absolute_url`, `parse_date`, `strip_html`, or `raw_html`). Template mode takes rsseverything-style `{%}` capture and `{*}` wildcard patterns if you're moving existing rules over and don't fancy rewriting them.

In CSS mode, a field's source can be `item` (pulled from the listing card) or `post` (fetched by following the item's link to the article page), so you can include full post bodies in your feed. Existing items are deduped by a SHA-256 hash of their link before any post fetch happens, and each refresh caps post fetches at 12 new items so an initial scrape doesn't hammer the site.

Title, link, and description templates accept named placeholders (`{title}`, `{body:raw}`) and positional ones (`{%1}`, `{%2}`). Values are HTML-escaped by default; add `:raw` to skip escaping.

APScheduler ticks once a minute and refreshes any feed whose `refresh_minutes` interval is due. SQLite keeps the latest 100 items per feed, and `/feeds/{slug}.xml` serves the latest 50 with a 5-minute cache header.

For SPAs that return an empty shell over plain HTTP, switch a feed's render mode to `browser` to fetch it with headless Chromium.

Here's roughly what a feed rule looks like (based on the seeded AISI Blog example):

```yaml
source_url: https://www.aisi.gov.uk/blog
item_selector: div.work-card-wrapper.w-dyn-item
fields:
  - { name: link,        source: item, selector: 'a[href*="/blog/"]',      attribute: href, transform: absolute_url }
  - { name: title,       source: item, selector: '[fs-list-field="title"]' }
  - { name: category,    source: item, selector: '[fs-list-field="category"]' }
  - { name: date,        source: item, selector: '[fs-list-field="date"]', transform: parse_date }
  - { name: description, source: item, selector: '[fs-list-field="description"]' }
  - { name: body,        source: post, selector: 'article',                transform: raw_html }
templates:
  title:       "{title}"
  link:        "{link}"
  description: "<p><strong>{category}</strong> - {date}</p><p>{description:raw}</p><hr>{body:raw}"
```

## Configuration and Docker

Public feeds (`/feeds/{slug}.xml`), feed status pages (`/feeds/{slug}`), and `/health` need no auth. The editor routes sit behind a single password cookie.

| Variable | Default | Notes |
|---|---|---|
| `EDITOR_PASSWORD` | unset | Password for the web editor. If unset, editor routes redirect to `/disabled` while public feeds keep serving. |
| `SESSION_SECRET` | `dev-secret-change-me` | Signs the 30-day session cookie. Set a random 32+ byte value in production. |
| `BASE_URL` | `http://localhost:8000` | Public base URL for the RSS `self` link and `Secure` cookie flag on `https://`. |
| `DB_PATH` | `data/mkrss.sqlite3` | Path to the SQLite file (defaults to `/app/data/mkrss.sqlite3` in the Dockerfile). |

A `Dockerfile` is included with Chromium preinstalled. Mount a persistent volume at `/app/data` and pass the env vars above:

```bash
docker build -t mkrss .
docker run -p 8000:8000 \
  -v mkrss-data:/app/data \
  -e BASE_URL=https://rss.example.com \
  -e EDITOR_PASSWORD='change-me' \
  -e SESSION_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')" \
  mkrss
```

## Docs and links

- [`llms.txt`](llms.txt) - HTTP routes, extraction rules, Python modules, and env vars
- [`AGENTS.md`](AGENTS.md) - repo layout, invariants, and dev commands for coding agents working in here

## License

MIT.
