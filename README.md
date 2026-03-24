# LinkedIn Daily Tech News Automation Agent (Cloud Edition)

Production-ready FastAPI automation system that fetches daily tech news, generates structured LinkedIn posts with Gemini, uploads images, publishes to a LinkedIn **organization page**, mirrors to Telegram, and runs on a fixed IST schedule.

---

## Features

- ✅ Fetches trending tech news for 3 daily categories
- ✅ Generates polished LinkedIn content using Gemini API
- ✅ Uploads image assets to LinkedIn and publishes via UGC Posts API
- ✅ Posts as **organization** (`urn:li:organization:{id}`), not personal profile
- ✅ Sends same post + image to Telegram
- ✅ Tracks daily post numbering (`1.1`, `1.2`, `1.3`, `2.1`...)
- ✅ Prevents duplicate topics on same day
- ✅ Includes OAuth 2.0 auth URL + callback + token refresh handling
- ✅ Render/Railway compatible with background scheduler + active web server

---

## Daily Schedule (IST)

- **10:00 AM** → Programming Languages
- **6:00 PM** → AI News
- **2:00 AM** → MNC News

Implemented using APScheduler with `Asia/Kolkata` timezone.

---

## Project Structure

```text
linkedin-automation/
│
├── app/
│   ├── main.py
│   ├── scheduler.py
│   ├── bootstrap.py
│   ├── config.py
│   ├── constants.py
│   ├── linkedin_api/
│   │   ├── auth.py
│   │   ├── post.py
│   │   ├── media.py
│   ├── services/
│   │   ├── automation_agent.py
│   │   ├── news_fetcher.py
│   │   ├── content_generator.py
│   │   ├── image_fetcher.py
│   │   ├── telegram_sender.py
│   ├── db/
│   │   ├── database.py
│   └── utils/
│       └── http.py
│
├── docs/
│   └── architecture.md
├── requirements.txt
├── .env.example
├── Procfile
├── runtime.txt
└── README.md
```

---

## Environment Variables

Copy `.env.example` to `.env` and configure:

```env
GEMINI_API_KEY=
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

LINKEDIN_CLIENT_ID=
LINKEDIN_CLIENT_SECRET=
LINKEDIN_REDIRECT_URI=
LINKEDIN_ORG_ID=
```

Other optional knobs are already included in `.env.example`.

---

## Local Setup

1. **Create and activate virtual environment**
2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
3. **Create env file**
   ```bash
   copy .env.example .env
   ```
4. **Run app**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
5. Open:
   - `http://localhost:8000/health`
   - `http://localhost:8000/docs`

---

## LinkedIn API Access Setup (Organization Posting)

## 1) Create LinkedIn Developer App

- Go to LinkedIn Developer Portal
- Create app and link it to your company page

## 2) Add Products / Access

Request/enable products required for organization posting:

- **Share on LinkedIn**
- **Marketing Developer Platform** (or equivalent organization social posting access)

> LinkedIn approval requirements vary by region/account type. Ensure org posting permissions are granted before production use.

## 3) Configure OAuth

- Set redirect URL in app settings to match `LINKEDIN_REDIRECT_URI`
- Example callback route in this app:
  - `https://your-domain.com/auth/linkedin/callback`

## 4) Required Scopes

Default configured scopes:

- `r_liteprofile`
- `r_emailaddress`
- `rw_organization_admin`
- `w_organization_social`
- `offline_access`

## 5) Get Organization ID

Use your company page URL or LinkedIn org APIs/admin tooling to find org ID, then set:

```env
LINKEDIN_ORG_ID=12345678
```

App uses this as author:

`urn:li:organization:{LINKEDIN_ORG_ID}`

---

## OAuth Flow (How It Works)

1. Call `GET /auth/linkedin/url`
2. Open returned `authorization_url` in browser
3. Approve app permissions
4. LinkedIn redirects to `/auth/linkedin/callback`
5. App exchanges `code` for access/refresh tokens and stores in SQLite
6. Token refresh is handled automatically when near expiry
   - Manual refresh endpoint: `POST /auth/linkedin/refresh`

Check status:

- `GET /auth/linkedin/status`

---

## Key API Endpoints

- `GET /health` → app + scheduler + token health
- `GET /auth/linkedin/url` → authorization URL
- `GET /auth/linkedin/callback` → OAuth callback handler
- `POST /auth/linkedin/refresh` → refresh token manually
- `GET /linkedin/profile/me` → test profile API + org URN visibility
- `POST /posts/run/{category_key}` → trigger manual run
- `GET /posts/recent` → recent posting history
- `GET /scheduler/jobs` → cron schedule visibility

Valid `category_key` values:

- `programming_languages`
- `ai_news`
- `mnc_news`

---

## Deployment — Render

1. Push repo to GitHub
2. Create **Web Service** on Render
3. Use:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Add all environment variables from `.env.example`
5. Deploy

Because scheduler runs inside FastAPI lifespan, scheduled jobs run while web dyno is alive.

---

## Deployment — Railway

1. Create new Railway project from GitHub repo
2. Ensure install command uses `requirements.txt`
3. Set start command:
   - `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Add environment variables
5. Deploy

---

## Persistence Note (Free Tier)

This project uses SQLite (`app_data.sqlite3`). On free cloud tiers, filesystem may be ephemeral depending on provider plan.

- For persistent history/tokens, attach a persistent volume (if available), or
- Move DB layer to managed Postgres for long-term production reliability.

---

## Reliability & Production Readiness

- Retry mechanism with exponential backoff for HTTP calls
- Token refresh handling + OAuth state protection
- Structured logging
- Failure tracking in DB with error message storage
- Clean modular architecture for maintainability

For deep technical flow, see: `docs/architecture.md`
