# AGENTS.md

Guide for coding agents working in the `mkrss` repository.
For HTTP routes, extraction syntax, and module reference, see `llms.txt`.

## Dev commands

```bash
uv sync
uv run pytest -q
uvx ruff check .
uvx ruff format --check .
uv run python scripts/seed.py            # optional: seed example feed if DB is empty
uv run uvicorn mkrss.main:app --reload
```

Tests run completely offline using static HTML fixtures in `tests/fixtures/` and stubbed `Fetcher` subclasses; Chromium does not need to be installed for `pytest` (run `uv run playwright install chromium` only when testing `render_mode="browser"` manually). CI (`.github/workflows/ci.yml`) runs `uvx ruff check .`, `uvx ruff format --check .`, `uv sync`, and `uv run pytest -q` on pushes and pull requests to `main`.

## Repository layout

```text
src/mkrss/
  __init__.py             # __version__
  main.py                 # FastAPI app, lifespan (DB/Fetcher/APScheduler), HTTP + HTMX routes
  config.py               # Config dataclass and env loading
  auth.py                 # Signed cookie sessions (itsdangerous) + constant-time password check
  models.py               # Feed, FeedField, Item, ExtractedItem, extraction specs
  db.py                   # SQLite connection, forward-only MIGRATIONS, CRUD, item pruning
  fetch.py                # Async httpx client + lazy Playwright Chromium fetcher
  extractor_css.py        # selectolax CSS item/post extraction + field transforms
  extractor_template.py   # rsseverything-style {%}/{*} regex extraction
  templating.py           # Safe HTML-escaping template renderer with :raw opt-out
  pipeline.py             # Shared extract -> enrich_with_post -> render_items pipeline
  refresh.py              # refresh_one() dedupe/post-fetch/insert + scheduler tick()
  rss.py                  # RSS 2.0 XML builder (feedgen)
  slugs.py                # Slugify + random 4-byte hex suffix generator
  templates/              # Jinja2 templates (base, index, feed_edit, feed_detail, _items_preview, login, disabled)
  static/                 # CSS assets
scripts/
  seed.py                 # Seeds AISI Blog example feed when DB has no feeds
tests/
  fixtures/               # Offline HTML fixtures (aisi_blog.html, aisi_post.html)
  test_*.py               # Pytest suite (pytest-asyncio auto mode)
Dockerfile                # Python 3.12-slim + uv + Chromium
Procfile                  # Web process command
.github/workflows/ci.yml  # Lint, format check, pytest, deploy
```

## Critical invariants

1. **Forward-only SQLite migrations (`db.py`)**:
   - `connect()` uses `isolation_level=None`, `check_same_thread=False`, `PRAGMA foreign_keys = ON`, and `PRAGMA journal_mode = WAL`.
   - Never edit or reorder existing entries in `MIGRATIONS`. Append new SQL statements to the end; `migrate()` tracks applied 1-based indices in `schema_version`.
2. **Deduplicate before post-page fetches (`refresh.py`)**:
   - Item GUIDs are `sha256(link.encode()).hexdigest()`. `refresh_one()` renders `link_template` and skips GUIDs already stored for that feed *before* calling `enrich_with_post()`, so steady-state refreshes never re-fetch article pages.
   - Post-page fetches are capped at `POST_FETCH_LIMIT_PER_REFRESH = 12` per refresh. Excess new items still get inserted with post fields defaulted to `""` (`setdefault`) so template rendering does not fail with `TemplateError`.
   - `prune_items()` retains the latest 100 items per feed (`first_seen_at DESC, id ASC`); `/feeds/{slug}.xml` serves up to 50 items.
3. **HTML escaping by default (`templating.py`)**:
   - `render()` escapes all placeholder values with `html.escape(..., quote=True)` unless `:raw` is specified. Unknown placeholders, unsupported format specs, and malformed braces must raise `TemplateError`.
   - Positional `{%1}`, `{%2}`, ... placeholders normalise to `{p1}`, `{p2}`, ... matching `extractor_template.py`.
4. **Shared preview and refresh pipeline (`pipeline.py`)**:
   - Both `refresh_one()` and `POST /feeds/{slug}/test` use `pipeline.extract()`, `pipeline.enrich_with_post()`, and `pipeline.render_items()`. Keep preview and refresh semantics aligned (preview slices to `extracted[:3]` and never writes to SQLite).
5. **Auth boundary (`main.py`, `auth.py`)**:
   - `GET /health`, `GET /feeds/{slug}.xml`, and `GET /feeds/{slug}` are public. Every editor and mutation route MUST call `_editor_or_redirect(request)`.
   - When `EDITOR_PASSWORD` is unset, editor routes redirect (`303`) to `/disabled` while public routes stay up.
   - Password checks MUST use `secrets.compare_digest`. Session cookies set `httponly=True`, `samesite="lax"`, and `secure=cfg.base_url.startswith("https://")`.
6. **Lazy browser lifecycle and concurrency (`fetch.py`)**:
   - Playwright Chromium launches lazily under `self._browser_lock` on the first `render_mode="browser"` request and limits concurrency via `BROWSER_CONCURRENCY = 2` (`asyncio.Semaphore`). Always close each browser context in a `finally` block and clean up browser and `httpx` clients in `Fetcher.stop()`.

## Style and conventions

- Python 3.12+ (`requires-python = ">=3.12"`), `hatchling` build backend, `src/` layout.
- Ruff config in `pyproject.toml`: `line-length = 110`, `target-version = "py312"`, lint rules `E, F, I, UP, B, SIM`. Run both `uvx ruff check .` and `uvx ruff format --check .`.
- Pytest uses `asyncio_mode = "auto"` and `pythonpath = ["src"]`.
- Keep `version` in `pyproject.toml` and `__version__` in `src/mkrss/__init__.py` aligned when cutting a release.
