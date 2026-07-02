# Conflict OSINT Aggregator

Self-hosted open-source intelligence platform that aggregates conflict data — primarily
the Russia–Ukraine war, extensible to any conflict. It continuously ingests Telegram
channels and RSS feeds, detects each post's language, and translates non-English content
to English with your own [Ollama](https://ollama.com) server. No paid APIs required.

```
Telegram (t.me/s scraper ─ no keys)  ┐
Telegram (MTProto/Telethon ─ opt-in) ├─▶ worker ─▶ PostgreSQL ─▶ FastAPI ─▶ Next.js UI
RSS / Atom feeds                     ┘      │
                                            └─▶ Ollama (language ▶ English translation)
```

## Features

- **Telegram ingestion without any credentials** — polls public channel web previews
  (`t.me/s/<channel>`). Optionally activate the full MTProto client by creating free
  API credentials at [my.telegram.org](https://my.telegram.org).
- **RSS/Atom feeds** for news sites and analysis blogs (ISW, Kyiv Independent, …).
- **Automatic translation** via Ollama: local language detection queues non-English
  posts; a worker translates them with a strict translation prompt. If Ollama is down,
  items wait in the queue — nothing is lost.
- **Multi-conflict**: sources are grouped by conflict; add new conflicts from the UI.
- **Full-text search** (PostgreSQL FTS) across original *and* translated text.
- **Feed UI** with per-item original/translation toggle, media thumbnails, filters by
  conflict / source / language, and source health monitoring.

## Quickstart

Requirements: Docker + Docker Compose, and an Ollama server with a model pulled
(e.g. `ollama pull qwen2.5:7b`).

```bash
cp .env.example .env      # set OLLAMA_BASE_URL (+ OLLAMA_API_KEY if your server needs one)
docker compose up -d --build
```

Open **http://localhost:3000**. The first run seeds the Russia–Ukraine conflict with a
starter set of sources (DeepState UA, WarTranslated, ASTRA, Meduza EN); items start
appearing within a minute and translations follow as the queue drains.

> Ollama on the same machine? `OLLAMA_BASE_URL=http://host.docker.internal:11434`
> (the compose file maps `host.docker.internal` to the host gateway on Linux too).

## Adding sources

**Sources → Add source** in the UI:

| Type | Identifier | Notes |
|------|-----------|-------|
| Telegram (no API keys) | `@channel`, `t.me/channel`, or bare handle | Public channels with web preview enabled; sees the ~20 most recent posts per poll |
| Telegram API | same | Full history and preview-disabled channels; needs one-time setup below |
| RSS / Atom | feed URL | Any feed; also how you cover other conflicts |

Everything can also be done via the REST API (`http://localhost:8000/docs`).

Note: a few sites (e.g. understandingwar.org) block requests from datacenter IPs, so
they may work from a home connection but not from a cloud host — the source row shows
the exact fetch error either way.

## Enabling the full Telegram API (optional)

The keyless scraper covers most large public channels. For full message history or
channels without a web preview:

1. Create API credentials (free) at <https://my.telegram.org> → *API development tools*.
2. Put `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` in `.env`.
3. Log in once (interactive prompt for phone number + code; session persists in a volume):

   ```bash
   docker compose run --rm worker python -m app.telegram_login
   docker compose up -d
   ```

4. The "Telegram API" source type is now selectable in the UI.

## Configuration

All settings are environment variables (see `.env.example`):

| Variable | Default | Purpose |
|----------|---------|---------|
| `OLLAMA_BASE_URL` | *(empty = translation off)* | Ollama server URL |
| `OLLAMA_API_KEY` | *(empty)* | Sent as `Authorization: Bearer …` if set |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Any pulled model; multilingual models translate best |
| `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` | *(empty = MTProto off)* | my.telegram.org credentials |

Worker tuning (`POLL_TICK_SECONDS`, `TRANSLATE_BATCH_SIZE`, `TRANSLATE_MAX_ATTEMPTS`,
`TRANSLATE_MAX_CHARS`) has sensible defaults in `backend/app/config.py`.

## Development

Backend (Python 3.11+):

```bash
cd backend
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
docker run -d --name osint-pg -p 5433:5432 -e POSTGRES_PASSWORD=test postgres:16-alpine

# parser + language tests run standalone; API tests need the throwaway Postgres:
TEST_DATABASE_URL=postgresql+asyncpg://postgres:test@localhost:5433/postgres .venv/bin/pytest

DATABASE_URL=postgresql+asyncpg://postgres:test@localhost:5433/postgres .venv/bin/alembic upgrade head
DATABASE_URL=... .venv/bin/uvicorn app.main:app --reload   # API on :8000
DATABASE_URL=... .venv/bin/python -m app.worker            # ingestion + translation
```

Frontend:

```bash
cd frontend
npm install
npm run dev        # proxies /api to http://localhost:8000 (override with API_URL)
```

## Architecture notes

- `backend/app/sources/` — pluggable ingestion. Each plugin implements
  `fetch_new(source) -> list[RawItem]`; dedupe is handled centrally by a
  `(source_id, external_id)` unique constraint, so plugins can safely re-return
  already-seen posts. Add a new source type by dropping in a plugin and registering it
  in `app/sources/__init__.py`.
- `backend/app/worker.py` — one asyncio process, two loops: source polling (per-source
  intervals, errors recorded on the source row) and translation (newest first, bounded
  retries, resets stuck items on restart).
- Language detection is local (`langdetect`) so the LLM is only used for actual
  translation.
- The Next.js server proxies `/api/*` to the backend, so the browser only ever talks
  to one origin.

## Legal / ethical

This tool aggregates only publicly available information (public channel previews,
public feeds) for monitoring and research. Respect the terms of service of the
platforms you ingest from, and be mindful that OSINT about active conflicts can
contain graphic content and disinformation — treat single-source claims accordingly.
