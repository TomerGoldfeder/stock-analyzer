# Job Hunter 🔍

Automated daily job notifications via Telegram. Searches JSearch (RapidAPI) for
roles matching your configured profiles, deduplicates across runs using SQLite,
and fires Telegram messages for anything new — all driven by GitHub Actions.

## How it works

```
GitHub Actions (9 AM Israel time)
        │
        ▼
  fetcher.py  ──── JSearch API (RapidAPI)
        │
        ▼
  filter.py   ──── exclude keywords, recency, within-run dedup
        │
        ▼
  deduplicator.py ── SQLite (seen_jobs.db) ── skip already-seen jobs
        │
        ▼
  notifier.py ──── Telegram Bot API
```

## Setup

### 1. Create a Telegram Bot

1. Open Telegram and message **@BotFather**
2. Send `/newbot` and follow prompts → copy the **Bot Token**
3. Start a chat with your new bot (send it any message)
4. Get your **Chat ID** by visiting:
   `https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates`
   Look for `"chat":{"id": <YOUR_CHAT_ID>}`

### 2. Get a JSearch API Key

1. Sign up at [RapidAPI](https://rapidapi.com)
2. Subscribe to [JSearch](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch)
   (free tier: 200 requests/month)
3. Copy your **X-RapidAPI-Key**

### 3. Add GitHub Secrets

In your GitHub repo → **Settings → Secrets and variables → Actions → New secret**:

| Secret name          | Value                        |
|----------------------|------------------------------|
| `JSEARCH_API_KEY`    | Your RapidAPI key            |
| `TELEGRAM_BOT_TOKEN` | Token from @BotFather        |
| `TELEGRAM_CHAT_ID`   | Your Telegram chat ID        |

### 4. Customize search profiles

Edit `config/search_profiles.yaml`:

```yaml
searches:
  - query: "MLOps Engineer"
    location: "Israel"
    remote: true

filters:
  exclude_keywords: ["intern", "manager", "principal"]
  max_days_posted: 7
```

### 5. Push and let GitHub Actions run

The workflow triggers every day at **9:00 AM Israel time** (7:00 AM UTC).
You can also trigger it manually from the **Actions** tab → **Daily Job Hunt** → **Run workflow**.

## Local Usage

```bash
cd job-hunter
pip install -r requirements.txt

# Dry run (no notifications, no DB writes)
JSEARCH_API_KEY=xxx python main.py --dry-run

# Full run
JSEARCH_API_KEY=xxx TELEGRAM_BOT_TOKEN=xxx TELEGRAM_CHAT_ID=xxx python main.py

# Test your Telegram setup
TELEGRAM_BOT_TOKEN=xxx TELEGRAM_CHAT_ID=xxx python main.py --notify-only
```

## Running Tests

```bash
cd job-hunter
pip install pytest
pytest tests/ -v
```

## Telegram Message Format

**Summary header (when jobs found):**
```
📋 Found 4 new jobs today!
```

**Per job:**
```
🆕 MLOps Engineer — Wix
📍 Tel Aviv (Remote) | 🕐 2 days ago
🔗 https://linkedin.com/jobs/...
```

**When nothing new:**
```
🔍 Job Hunter ran — nothing new today.
```

## Project Structure

```
job-hunter/
├── .github/workflows/daily_job_hunt.yml   # GitHub Actions cron
├── job_hunter/
│   ├── fetcher.py        # JSearch API calls + pagination
│   ├── filter.py         # Keyword/recency/dedup filtering
│   ├── deduplicator.py   # SQLite seen-jobs tracking
│   └── notifier.py       # Telegram dispatch
├── config/
│   └── search_profiles.yaml
├── data/
│   └── seen_jobs.db      # gitignored, cached in Actions
├── tests/
│   └── test_filter.py
├── main.py
└── requirements.txt
```

## SQLite Persistence in GitHub Actions

The `seen_jobs.db` file is persisted between runs using **GitHub Actions Cache**.
Entries older than 30 days are automatically purged to keep the DB small.

## Phase 2 Ideas

- **Claude API scoring** — rank jobs by relevance using an LLM
- **Application tracker** — mark jobs as applied/rejected/interviewing
- **Weekly digest** — summary of the week's opportunities
- **Additional sources** — Glassdoor, Jobmaster (Israel-specific)
