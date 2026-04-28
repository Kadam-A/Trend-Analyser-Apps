"""
main.py — Run the trend scraping and/or analysis pipeline.

Usage:
  python main.py                              # full run (scrape + analyze)
  python main.py --scrape-only               # scrape and save CSV, skip analysis
  python main.py --analyze-only              # analyze the most recent saved CSV
  python main.py --analyze-only exports/raw_trends_20240501_120000.csv  # specific file
  python main.py --skip-tiktok-deep          # skip TikTokApi deep scrape
  python main.py --skip-reddit               # skip Reddit scraping
  python main.py --keywords "ai tools,workout,budgeting"
"""

import os
import json
import asyncio
import argparse
import pandas as pd
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from scrapers.youtube_scraper import YouTubeTrendScraper
from scrapers.tiktok_scraper import TikTokCreativeCenterScraper, TikTokDeepScraper
from scrapers.reddit_scraper import RedditScraper
from analyzer.trend_analyzer import TrendAnalyzer

EXPORTS_DIR = Path("exports")
EXPORTS_DIR.mkdir(exist_ok=True)


def get_env(key: str, prompt_text: str) -> str:
    val = os.environ.get(key)
    if not val:
        val = input(f"Enter {prompt_text}: ").strip()
    return val


def _tag(items: list[dict], source: str) -> list[dict]:
    """Stamp a source label onto each item dict in-place."""
    for item in items:
        item["source"] = source
    return items


async def scrape(args, timestamp: str) -> tuple[pd.DataFrame, Path]:
    """Scrape YouTube, TikTok, and Reddit, save raw CSV, return (dataframe, csv_path)."""
    # ── 1. YouTube ─────────────────────────────────────────────────────────────
    print("\n📺 Scraping YouTube trends...")
    yt_key = get_env("YOUTUBE_API_KEY", "YouTube Data API key")
    yt = YouTubeTrendScraper(api_key=yt_key)

    yt_trending = _tag(yt.get_trending_videos(region_code=args.region, max_results=50), "youtube_trending")
    yt_by_cat = _tag(yt.get_trending_by_category(region_code=args.region), "youtube_category")

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    yt_keyword = _tag(yt.search_keyword_trends(keywords, days_back=30), "youtube_keyword") if keywords else []

    yt_df = pd.DataFrame(yt_trending + yt_by_cat + yt_keyword).drop_duplicates(subset=["id"])
    print(f"  ✓ {len(yt_df)} YouTube items collected")

    # ── 2. TikTok Creative Center ──────────────────────────────────────────────
    print("\n🎵 Scraping TikTok Creative Center...")
    cc = TikTokCreativeCenterScraper()
    tt_hashtags = _tag(cc.get_trending_hashtags(region=args.region, period=7, limit=50), "tiktok_hashtag")
    tt_keywords = _tag(cc.get_trending_keywords(region=args.region, period=7, limit=50), "tiktok_keyword")
    tt_industry = _tag(cc.get_industry_trends(region=args.region), "tiktok_industry")
    tt_cc_df = pd.DataFrame(tt_hashtags + tt_keywords + tt_industry)
    print(f"  ✓ {len(tt_cc_df)} TikTok Creative Center items collected")

    # ── 3. TikTok Deep (optional) ──────────────────────────────────────────────
    tt_deep_df = pd.DataFrame()
    if not args.skip_tiktok_deep:
        ms_token = os.environ.get("TIKTOK_MS_TOKEN", "")
        if ms_token:
            print("\n🔬 Scraping TikTok deep (TikTokApi)...")
            deep = TikTokDeepScraper(ms_token=ms_token)
            try:
                deep_videos = await deep.get_trending_videos(count=30)
                await deep.close()
                tt_deep_df = pd.DataFrame(_tag(deep_videos, "tiktok_deep"))
                print(f"  ✓ {len(tt_deep_df)} TikTok deep videos collected")
            except Exception as e:
                print(f"  ⚠ TikTok deep scrape failed: {e} (skipping)")
        else:
            print("  ℹ TIKTOK_MS_TOKEN not set — skipping deep scrape (set env var to enable)")

    # ── 4. Reddit ──────────────────────────────────────────────────────────────
    reddit_df = pd.DataFrame()
    if not args.skip_reddit:
        reddit_client_id = os.environ.get("REDDIT_CLIENT_ID", "")
        reddit_client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "")
        if reddit_client_id and reddit_client_secret:
            print("\n🔴 Scraping Reddit trends and problem posts...")
            try:
                reddit = RedditScraper(
                    client_id=reddit_client_id,
                    client_secret=reddit_client_secret,
                    user_agent=os.environ.get("REDDIT_USER_AGENT", "TrendAnalyserApp/1.0"),
                )
                reddit_items = (
                    _tag(reddit.get_trending_subreddits(), "reddit_trend") +
                    _tag(reddit.get_problem_posts(), "reddit_problem")
                )
                reddit_df = pd.DataFrame(reddit_items)
                print(f"  ✓ {len(reddit_df)} Reddit items collected")
            except Exception as e:
                print(f"  ⚠ Reddit scrape failed: {e} (skipping)")
        else:
            print("  ℹ REDDIT_CLIENT_ID not set — skipping Reddit (set env var to enable)")

    # ── 5. Combine and save ────────────────────────────────────────────────────
    all_dfs = [df for df in [yt_df, tt_cc_df, tt_deep_df, reddit_df] if not df.empty]
    combined_df = pd.concat(all_dfs, ignore_index=True)
    print(f"\n📊 Total items: {len(combined_df)}")

    raw_path = EXPORTS_DIR / f"raw_trends_{timestamp}.csv"
    combined_df.to_csv(raw_path, index=False)
    print(f"  ✓ Raw data saved → {raw_path}")

    return combined_df, raw_path


def analyze(combined_df: pd.DataFrame, timestamp: str, max_rows: int = 80) -> dict:
    """Run analysis on a dataframe, save and return results."""
    print("\n🤖 Running analysis...")
    openai_key = get_env("OPENAI_API_KEY", "OpenAI API key")
    analyzer = TrendAnalyzer(api_key=openai_key, max_rows=max_rows)
    results = analyzer.full_analysis(combined_df)

    analysis_path = EXPORTS_DIR / f"analysis_{timestamp}.json"
    with open(analysis_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"  ✓ Analysis saved → {analysis_path}")

    with open("exports/.latest", "w") as f:
        json.dump({"analysis": str(analysis_path)}, f)

    return results


def find_latest_csv() -> Path | None:
    """Return the most recently saved raw trends CSV, or None."""
    files = sorted(EXPORTS_DIR.glob("raw_trends_*.csv"))
    return files[-1] if files else None


async def run(args):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # ── Scrape-only mode ───────────────────────────────────────────────────────
    if args.scrape_only:
        combined_df, raw_path = await scrape(args, timestamp)
        with open("exports/.latest", "w") as f:
            json.dump({"raw": str(raw_path)}, f)
        print(f"\n✅ Scrape complete. Run analysis later with:")
        print(f"   python main.py --analyze-only {raw_path}")
        return

    # ── Analyze-only mode ──────────────────────────────────────────────────────
    if args.analyze_only is not None:
        csv_path = Path(args.analyze_only) if args.analyze_only else find_latest_csv()
        if not csv_path or not csv_path.exists():
            print("❌ No CSV found. Run scraping first: python main.py --scrape-only")
            return
        print(f"📂 Loading scraped data from {csv_path}...")
        combined_df = pd.read_csv(csv_path)
        print(f"  ✓ {len(combined_df)} items loaded")
        results = analyze(combined_df, timestamp, args.max_rows)
        _print_summary(results)
        print(f"\n✅ Done. Launch dashboard with: streamlit run app.py")
        return

    # ── Full run (scrape + analyze) ────────────────────────────────────────────
    combined_df, raw_path = await scrape(args, timestamp)
    results = analyze(combined_df, timestamp, args.max_rows)
    _print_summary(results)
    print(f"\n✅ Done. Launch dashboard with: streamlit run app.py")


def _print_summary(results: dict) -> None:
    print("\n" + "═" * 60)
    print("📈 TOP NICHES BY OPPORTUNITY")
    print("═" * 60)
    for i, niche in enumerate(results["scored_niches"][:5], 1):
        print(f"{i}. {niche['cluster']} — score: {niche['opportunity_score']:.1f}/10")
        print(f"   {niche['one_line_pitch']}")

    print("\n" + "═" * 60)
    print("💡 APP IDEAS")
    print("═" * 60)
    for idea in results["app_ideas"]:
        idea_type = idea.get("idea_type", "")
        label = f" [{idea_type}]" if idea_type else ""
        print(f"\n🚀 {idea['name']}{label}")
        print(f"   {idea['tagline']}")
        print(f"   Problem: {idea['problem']}")
        print(f"   Monetization: {idea['monetization']}")
        print(f"   MVP: {idea['mvp_scope']}")
        print(f"   Signal: {idea['trend_signal']}")

    signals = results.get("opportunistic_signals", [])
    if signals:
        print("\n" + "═" * 60)
        print("⚡ OPPORTUNISTIC SIGNALS")
        print("═" * 60)
        for s in signals:
            print(f"\n→ {s['signal']}")
            print(f"   Evidence: {s['evidence']}")
            print(f"   Action: {s['action']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trend Scraper + App Idea Generator")
    parser.add_argument("--region", default="US", help="Region code (US, GB, ZA, etc.)")
    parser.add_argument("--keywords", default="", help="Comma-separated keywords to track")
    parser.add_argument("--skip-tiktok-deep", action="store_true", help="Skip TikTokApi deep scrape")
    parser.add_argument("--skip-reddit", action="store_true", help="Skip Reddit scraping")
    parser.add_argument("--scrape-only", action="store_true",
                        help="Scrape and save CSV without running analysis")
    parser.add_argument("--analyze-only", nargs="?", const="", metavar="CSV_PATH",
                        help="Analyze an existing CSV (omit path to use the most recent)")
    parser.add_argument("--max-rows", type=int, default=80, metavar="N",
                        help="Max rows sent to the LLM per analysis call (default: 80)")
    args = parser.parse_args()
    asyncio.run(run(args))
