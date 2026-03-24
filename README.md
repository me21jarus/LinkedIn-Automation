# Daily Tech News - LinkedIn + Telegram Automation

Automates 3 daily posts for your LinkedIn page **Daily Tech News** and mirrors each post to Telegram.

## What it does
- Fetches trending topic-relevant news
- Deduplicates against previously posted content
- Uses Gemini to generate a clean LinkedIn post
- Publishes to LinkedIn Page + Telegram
- Maintains post numbering format: `day.slot` (example: `1.1`, `1.2`, `1.3`)

## Daily slots
- `morning` (10:00 AM IST): Programming language updates
- `evening` (6:00 PM IST): AI/LLM updates
- `night` (2:00 AM IST): Top MNC tech updates

## Project structure
- `main.py` - slot runner CLI entrypoint
- `app/pipeline.py` - end-to-end orchestration
- `app/collector.py` - topic news collection and ranking
- `app/writer.py` - Gemini post generation
- `app/publisher_linkedin.py` - LinkedIn publish client
- `app/publisher_telegram.py` - Telegram publish client
- `app/storage.py` - SQLite history, dedup, numbering

## Setup
0. Install Python first (required):
   - Download Python 3.11+ from https://www.python.org/downloads/
   - During install, enable **Add python.exe to PATH**
   - Verify:
   ```bash
   python --version
   ```

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy env file and set values:
   ```bash
   copy .env.example .env
   ```
3. Export env vars in your deployment provider (or load `.env` locally).

## Where DB is stored and how it is connected
- Database engine: **SQLite**
- Default file path: `data/daily_tech_news.db` (inside project folder)
- Controlled by env var: `DB_PATH`
- Connection is created in `app/storage.py` via:
  - `sqlite3.connect(db_path)`
  - tables auto-created: `posts`, `seen_articles`

### What is saved in DB
- `posts`: post number (like `1.1`), slot, generated content, source URLs, LinkedIn/Telegram IDs
- `seen_articles`: hashed article URLs/titles used for deduplication

> Note: In many cloud containers, local disk can be ephemeral. For long-term persistence use a mounted volume or move to Postgres.

## Run manually
```bash
python main.py --slot morning
python main.py --slot evening
python main.py --slot night
```

## Scheduler (cloud)
Create 3 cron jobs in Railway/Render/GitHub Actions:
- 10:00 IST → `python main.py --slot morning`
- 18:00 IST → `python main.py --slot evening`
- 02:00 IST → `python main.py --slot night`

If provider uses UTC, convert from IST:
- 10:00 IST = 04:30 UTC
- 18:00 IST = 12:30 UTC
- 02:00 IST = 20:30 UTC (previous day UTC)

## Deployment (Railway/Render quick steps)
1. Push this repo to GitHub.
2. Create new service from the repo in Railway/Render.
3. Set start command to a no-op web process or keep only cron jobs (platform dependent).
4. Add environment variables from `.env.example`.
5. Add 3 cron jobs with commands:
   - `python main.py --slot morning`
   - `python main.py --slot evening`
   - `python main.py --slot night`
6. Start with `DRY_RUN=true`, validate output/logs, then set `DRY_RUN=false`.

## Important notes
- Keep `DRY_RUN=true` for testing.
- Set `DRY_RUN=false` only after verifying your API credentials.
- Current LinkedIn publishing implementation sends text post; image upload endpoint flow can be added as next enhancement.
- News source uses HN Algolia free endpoint as base; you can add more sources for stronger coverage.

## Troubleshooting
### 1) `.env` not loading / missing env variables
- Ensure file is named exactly `.env` (not `.env.txt`)
- Ensure `.env` is in project root (same level as `main.py`)
- Run command from project root:
  ```bash
  python main.py --slot morning
  ```
- In `DRY_RUN=true`, only `GEMINI_API_KEY` is mandatory.

### 2) Storage / DB errors
- DB file should be auto-created at `data/daily_tech_news.db`.
- If you changed schema and old DB conflicts, delete the DB and rerun:
  ```bash
  del data\daily_tech_news.db
  ```
- Post numbering now avoids duplicate key collisions when manually rerunning slots.

### 3) `No news items found for selected slot`
- Collector now uses **multiple free sources + fallbacks**:
  - Hacker News Algolia (`search` + `search_by_date`)
  - Google News RSS search
- It also uses slot-specific fallback queries and then broad fallback queries.
- If this still appears, likely reason is temporary network/source issue; retry after 2–5 minutes.
- Quick connectivity checks from terminal:
  ```bash
  curl "https://hn.algolia.com/api/v1/search?query=python&tags=story"
  curl "https://news.google.com/rss/search?q=python&hl=en-IN&gl=IN&ceid=IN:en"
  ```