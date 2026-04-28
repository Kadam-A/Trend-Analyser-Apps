# 📈 Trend → App Idea Engine

Scrape YouTube & TikTok trends, cluster them with AI, and generate ranked app ideas.

## Architecture

```
trend_scraper/
├── scrapers/
│   ├── youtube_scraper.py     # YouTube Data API v3
│   ├── tiktok_scraper.py      # TikTok Creative Center + TikTokApi
│   └── reddit_scraper.py      # Reddit API via praw (problem posts + trending subs)
├── analyzer/
│   └── trend_analyzer.py      # OpenAI-powered cluster/score/ideate
├── exports/                   # Auto-generated CSVs + JSON
├── app.py                     # Streamlit dashboard
├── main.py                    # Orchestration entrypoint
└── requirements.txt
```

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt

# TikTok deep scraping (optional)
python -m playwright install chromium
```

### 2. Get API keys

**YouTube Data API v3** (free):
1. Go to https://console.cloud.google.com/
2. Create a project → Enable "YouTube Data API v3"
3. Create credentials → API key

**TikTok Creative Center**: No key needed — public endpoint.

**TikTok deep scraping** (optional):
1. Open tiktok.com in your browser while logged in
2. Open DevTools → Application → Cookies → tiktok.com
3. Copy the `msToken` cookie value

**OpenAI API key**: https://platform.openai.com/api-keys

**Reddit API** (free, read-only):
1. Go to https://www.reddit.com/prefs/apps
2. Click "Create another app..." → select **script**
3. Set redirect URI to `http://localhost:8080`
4. Copy the **client id** (shown below the app name) and **secret**
5. Set `REDDIT_USER_AGENT` to something like `TrendAnalyserApp/1.0 by u/yourusername`

Reddit scraping is enabled by default if credentials are set. Skip it with `--skip-reddit`.

### 3. Set environment variables
```bash
export YOUTUBE_API_KEY="your_key_here"
export OPENAI_API_KEY="your_key_here"
export TIKTOK_MS_TOKEN="your_ms_token"        # optional
export REDDIT_CLIENT_ID="your_client_id"      # optional
export REDDIT_CLIENT_SECRET="your_secret"     # optional
export REDDIT_USER_AGENT="TrendAnalyserApp/1.0 by u/yourusername"  # optional
```

Or create a `.env` file:
```
YOUTUBE_API_KEY=...
OPENAI_API_KEY=...
TIKTOK_MS_TOKEN=...             # optional
REDDIT_CLIENT_ID=...            # optional
REDDIT_CLIENT_SECRET=...        # optional
REDDIT_USER_AGENT=TrendAnalyserApp/1.0 by u/yourusername  # optional
```

## Usage

### Run the full pipeline
```bash
# Basic run (US trends)
python main.py

# With specific region + keywords
python main.py --region ZA --keywords "ai tools,fitness,personal finance"

# Skip TikTok deep scraping (if no ms_token)
python main.py --skip-tiktok-deep
```

### Launch the dashboard
```bash
streamlit run dashboard/app.py
```

### Outputs
- `exports/raw_trends_<timestamp>.csv` — all scraped data
- `exports/analysis_<timestamp>.json` — clusters, scores, app ideas

## How it works

1. **YouTube scraper** hits the Data API for trending videos + category breakdowns + keyword searches
2. **TikTok Creative Center** scraper hits TikTok's public Creative Center API for trending hashtags and keywords (no auth needed)
3. **TikTok deep scraper** (optional) uses browser automation via TikTokApi to get video-level detail
4. **Reddit scraper** (optional) uses the official Reddit API via praw to find problem posts and complaint threads — these are the strongest pain point validation signals in the pipeline
5. **OpenAI analyzer** (`gpt-4o-mini`) runs 3-stage pipeline:
   - *Cluster*: groups items into 6–10 coherent topic niches
   - *Score*: rates each niche on market size, pain clarity, monetization, competition, feasibility
   - *Ideate*: generates 3 concrete, buildable app ideas with MVP scopes and monetization models
5. **Streamlit dashboard** visualizes everything with interactive charts + CSV export

## Tips

- Run weekly and compare `analysis_*.json` files to spot rising vs fading trends
- Use `--region ZA` for South African-specific trends
- The TikTok Creative Center works without any auth — start here if you're just testing
- Adjust the `CATEGORY_MAP` in `youtube_scraper.py` to focus on categories you care about
- Edit the scoring weights in `trend_analyzer.py` → `score_niches()` to match your strengths (e.g. upweight `build_feasibility` if you're a solo dev)
