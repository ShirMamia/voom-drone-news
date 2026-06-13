# VOOM Drone News

A lightweight news aggregation service that fetches drone-related articles from [News API](https://newsapi.org), stores them persistently in SQLite, and exposes them through a FastAPI backend and a browser-based UI.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn |
| Database | SQLite, SQLAlchemy 2.x |
| Validation | Pydantic v2, pydantic-settings |
| HTTP client | httpx |
| Frontend | Vanilla HTML / CSS / JavaScript |
| Tests | pytest |

---

## Features

- Fetch recent drone-related articles from News API on demand
- Persist articles to a local SQLite database
- URL-based duplicate prevention — the same article is never stored twice
- Case-insensitive keyword search across title, description, content, author, and source name
- Responsive web UI for browsing, searching, and triggering a refresh
- Health check endpoint
- Interactive API docs via Swagger UI (`/docs`)
- Automated test suite with isolated in-memory database and mocked external API calls

---

## Project Structure

```
voom-drone-news/
├── app/
│   ├── config.py          # Settings loaded from environment / .env
│   ├── database.py        # SQLAlchemy engine, session, Base
│   ├── models.py          # Article ORM model
│   ├── schemas.py         # Pydantic response schemas
│   ├── crud.py            # DB read/write helpers
│   ├── news_client.py     # News API HTTP client
│   ├── ingestion.py       # Fetch → parse → save pipeline
│   └── routers/
│       └── news.py        # /api/news endpoints
├── static/
│   └── index.html         # Single-page frontend
├── tests/
│   ├── conftest.py        # Shared fixtures and make_article factory
│   ├── test_crud.py       # Database layer tests
│   ├── test_ingestion.py  # Ingestion pipeline tests
│   └── test_api.py        # HTTP endpoint tests
├── .env.example
├── requirements.txt
└── README.md
```

---

## Setup (Windows / Conda)

**1. Create and activate a Conda environment**

```bash
conda create -n voom-drone-news python=3.11 -y
conda activate voom-drone-news
```

**2. Install dependencies**

```bash
python -m pip install -r requirements.txt
```

**3. Configure environment variables**

Anaconda Prompt / CMD:

```cmd
copy .env.example .env
```

PowerShell:

```powershell
Copy-Item .env.example .env
```

Open `.env` and set your News API key:

```
NEWS_API_KEY=your_actual_key_here
```

A free key is available at [https://newsapi.org/register](https://newsapi.org/register).

The app starts without a key — only the refresh endpoint requires one.

---

## Running the App

```bash
python -m uvicorn app.main:app --reload
```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in a browser.

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Serves the web UI |
| `GET` | `/health` | Health check — returns `{"status": "ok"}` |
| `GET` | `/api/news` | List articles (supports `keyword`, `limit`, `offset`) |
| `GET` | `/api/news?keyword=<text>` | Filter articles by keyword |
| `POST` | `/api/news/refresh` | Fetch drone-related articles from News API and save new ones |
| `GET` | `/docs` | Interactive Swagger UI |

### Query parameters for `GET /api/news`

| Parameter | Type | Default | Constraints |
|---|---|---|---|
| `keyword` | string | — | max 200 chars |
| `limit` | int | 20 | 1–100 |
| `offset` | int | 0 | ≥ 0 |

---

## Running Tests

```bash
python -m pytest tests/ -v
```

All tests should pass. No real News API calls are made during testing — external calls are patched and the test suite uses an isolated in-memory SQLite database.

To run a single file:

```bash
python -m pytest tests/test_crud.py -v
python -m pytest tests/test_ingestion.py -v
python -m pytest tests/test_api.py -v
```

## Verification

The current test suite was run successfully with:

```bash
python -m pytest tests/ -v
```

Current result:

```
51 passed
```

---

## Environment Variables

All variables are optional except `NEWS_API_KEY` (required for refresh). Defaults are shown.

| Variable | Default | Description |
|---|---|---|
| `NEWS_API_KEY` | — | News API authentication key |
| `DATABASE_URL` | `sqlite:///./drone_news.db` | SQLAlchemy connection string |
| `NEWS_REFRESH_ON_STARTUP` | `false` | Fetch articles automatically when the server starts |
| `NEWS_API_PAGE_SIZE` | `50` | Number of articles to request per refresh (1–100) |
| `NEWS_API_TIMEOUT_SECONDS` | `10` | HTTP timeout for News API requests (1–60) |

---

## Design Decisions

- **SQLite** — sufficient for a local assignment; no external database process required.
- **FastAPI** — provides automatic request validation, clear routing, and Swagger docs with minimal boilerplate.
- **Vanilla frontend** — keeps the assignment self-contained with no build tooling.
- **Manual refresh** — avoids consuming News API quota unintentionally; the server starts cleanly without a key.
- **URL deduplication** — unique constraint on `articles.url` with per-row `IntegrityError` handling ensures idempotent ingestion.
- **Startup refresh is opt-in** — `NEWS_REFRESH_ON_STARTUP=true` enables it; if the key is missing the server logs a warning and continues normally.

---

## Limitations and Potential Improvements

- **News API plan limitations** apply, including request limits, development-only usage, and limited historical search availability.
- **No background scheduler** — refresh is triggered manually via the UI or API.
- **No authentication** — endpoints are open; not suitable for production as-is.
- **No deployment configuration** — no Docker, no CI/CD pipeline.
- **Author detail endpoint** not implemented (optional requirement, out of scope).
