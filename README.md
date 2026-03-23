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
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy env file and set values:
   ```bash
   copy .env.example .env
   ```
3. Export env vars in your deployment provider (or load `.env` locally).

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

## Important notes
- Keep `DRY_RUN=true` for testing.
- Set `DRY_RUN=false` only after verifying your API credentials.
- Current LinkedIn publishing implementation sends text post; image upload endpoint flow can be added as next enhancement.
- News source uses HN Algolia free endpoint as base; you can add more sources for stronger coverage.