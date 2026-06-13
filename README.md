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

## Assignment Compliance

### Base Requirements

| Requirement | Status | Implementation |
|---|---|---|
| Application for drone-news audience | Implemented | FastAPI backend + responsive web UI for browsing drone news |
| Store and maintain worldwide drone news via News API | Implemented | `app/news_client.py` fetches from News API; relevance filter applied before persistence |
| Persistent storage | Implemented | SQLite via SQLAlchemy 2.x; `drone_news.db` file survives restarts |
| HTTP server returning latest news | Implemented | `GET /api/news` — paginated JSON with `articles` and `total` |
| Keyword content filtering | Implemented | `keyword` query param; case-insensitive search across title, description, content, author, and source name |
| Web page showing recent headlines | Implemented | `static/index.html` served at `GET /` |
| Search from the web page | Implemented | Search input + button triggers `GET /api/news?keyword=` and updates the displayed results |

### Bonus Requirements

| Requirement | Status | Implementation |
|---|---|---|
| Enhanced web page | Implemented | Responsive CSS grid; article cards with image/placeholder, title, source, author, date, description; loading, error, and empty states; one-click refresh; keyboard support |
| Author information endpoint | Not implemented | Optional bonus; out of scope for this submission — see [Limitations](#limitations-and-potential-improvements) |
| Unit tests | Implemented | 62 tests across `test_crud.py`, `test_ingestion.py`, `test_api.py`; isolated in-memory SQLite; no real News API calls |

---

## Features

- Fetch recent drone-related articles from News API on demand
- Drone-relevance filter applied before persistence: only articles whose title, description, or content mention drone-related terms are stored; source name alone does not qualify an article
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
│   ├── ingestion.py       # Fetch → validate → filter → save pipeline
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
62 passed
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
- **Drone-relevance filtering** — after fetching from News API, each article is checked against drone-related terms (single words via word-boundary regex; phrases via substring match) across title, description, and content. Articles that do not match are discarded before persistence. Source name is intentionally excluded from this check to avoid false positives.

---

## Limitations and Potential Improvements

- **News API plan limitations** apply, including request limits, development-only usage, and limited historical search availability.
- **No background scheduler** — refresh is triggered manually via the UI or API.
- **No authentication** — endpoints are open; not suitable for production as-is.
- **No deployment configuration** — no Docker, no CI/CD pipeline.
- **No location data** — News API does not provide a consistent location field; location is not displayed.
- **Author information endpoint not implemented** (optional bonus requirement, out of scope for this submission). A future iteration would:
  - Add `GET /api/authors/{author_name}`
  - Normalize the author name (trim, lowercase, handle multi-word names)
  - Query the Wikipedia API or a similar public source for a short bio and profile URL
  - Return the result when available; return a structured "not found" response for missing or ambiguous names
  - Cache results to avoid redundant lookups on repeated requests