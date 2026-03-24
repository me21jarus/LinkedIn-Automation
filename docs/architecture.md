# LinkedIn Daily Tech News Automation Agent — Architecture

## 1) High-Level System Design

This project is a modular FastAPI service that continuously runs as a web app while APScheduler executes scheduled background jobs (IST timezone). Each job performs one end-to-end automation cycle for a target category:

1. Fetch latest news candidates
2. Select a unique topic for the day (no duplicates)
3. Generate structured LinkedIn content using Gemini
4. Fetch an image URL
5. Upload image to LinkedIn Assets API
6. Publish UGC post as organization page
7. Mirror content to Telegram
8. Persist status/result in SQLite

### Core Runtime Components

- **FastAPI app (`app/main.py`)**
  - Exposes health/auth/manual-trigger endpoints
  - Keeps web service alive on Render/Railway
- **APScheduler (`app/scheduler.py`)**
  - Runs cron jobs for 3 categories in IST
- **Automation Orchestrator (`app/services/automation_agent.py`)**
  - Coordinates all service modules in one pipeline
- **SQLite Database (`app/db/database.py`)**
  - Persists OAuth tokens, OAuth state, day numbering, posts, and run outcomes

---

## 2) Module Responsibilities

## `app/linkedin_api/`

- **`auth.py`**
  - Generates OAuth authorization URL with CSRF state
  - Handles callback code exchange
  - Stores access/refresh token in DB
  - Refreshes expired access token
- **`media.py`**
  - Registers upload with LinkedIn Assets API
  - Downloads external image and uploads binary to LinkedIn upload URL
  - Returns uploaded asset URN
- **`post.py`**
  - Fetches authenticated profile (`/me`) for validation/debug
  - Creates organization UGC post with text + optional image asset
  - Maps post URN to activity URN and share URL

## `app/services/`

- **`news_fetcher.py`**
  - Retrieves news via Google News RSS search
  - Normalizes topic and creates deterministic topic hash
- **`content_generator.py`**
  - Calls Gemini API for structured LinkedIn-ready output
  - Falls back to deterministic template if Gemini fails
- **`image_fetcher.py`**
  - Builds royalty-free Unsplash source URL for relevant imagery
- **`telegram_sender.py`**
  - Mirrors post + image to Telegram chat via Bot API
- **`automation_agent.py`**
  - Orchestrates full posting workflow and database state transitions

## `app/db/`

- **`database.py`**
  - Tables:
    - `oauth_tokens`
    - `oauth_states`
    - `posting_days`
    - `posts`
  - Enforces per-day uniqueness and post numbering scheme (`dayIndex.sequence`)

---

## 3) Scheduling & Timezone Strategy

Scheduler timezone is explicitly set to `Asia/Kolkata`.

Configured cron jobs:

- **10:00 AM IST** → `programming_languages`
- **6:00 PM IST** → `ai_news`
- **2:00 AM IST** → `mnc_news`

APScheduler options used:

- `max_instances=1`
- `coalesce=True`
- `misfire_grace_time=1800`

This avoids duplicate simultaneous runs and handles short worker delays gracefully.

---

## 4) Data Flow Diagram (Text)

```text
APScheduler Trigger (IST)
        |
        v
DailyAutomationAgent
        |
        +--> NewsFetcherService --> candidate topics
        |
        +--> Database (dedupe + reserve post number)
        |
        +--> ContentGeneratorService (Gemini)
        |
        +--> ImageFetcherService (image URL)
        |
        +--> LinkedInMediaService (asset upload)
        |
        +--> LinkedInPostService (UGC post as organization)
        |
        +--> TelegramSenderService (mirror)
        |
        +--> Database (mark POSTED/FAILED)
```

---

## 5) LinkedIn API Interaction Sequence

### OAuth 2.0

1. `GET /auth/linkedin/url` → generated authorization URL with state
2. LinkedIn redirects to `/auth/linkedin/callback?code=...&state=...`
3. App validates state and exchanges code at `/oauth/v2/accessToken`
4. Access and refresh tokens are persisted in SQLite
5. Before API calls, token validity is checked and refreshed if needed

### Posting (Organization)

1. Register media upload (`POST /v2/assets?action=registerUpload`)
2. Upload binary image (`PUT uploadUrl`)
3. Publish post (`POST /v2/ugcPosts`) with:
   - `author = urn:li:organization:{orgId}`
   - `shareCommentary.text`
   - `media` with uploaded asset URN

---

## 6) Reliability & Error Handling

- HTTP helper includes retry with exponential backoff for transient failures
- OAuth state TTL and one-time consumption protects callback flow
- If Gemini fails, fallback content template prevents schedule breakage
- Failed runs are persisted with status/error for observability
- Scheduler never blocks the web service
