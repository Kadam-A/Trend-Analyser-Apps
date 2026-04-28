"""
TikTok Trend Scraper

Two data sources:
  1. TikTok Creative Center (no auth needed) - trending hashtags, keywords
  2. TikTokApi (unofficial, uses Playwright) - for video-level detail if needed

Install deps:
  pip install TikTokApi playwright
  python -m playwright install chromium
"""

import time
import random
import requests
import pandas as pd


# ─── Source 1: TikTok Creative Center (public, no auth) ──────────────────────

class TikTokCreativeCenterScraper:
    """
    Scrapes trend data from TikTok's public Creative Center.
    No API key needed. Covers hashtags, keywords, music, creators.
    """

    BASE = "https://ads.tiktok.com/creative_radar_api/v1"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://ads.tiktok.com/business/creativecenter/",
    }

    def _get(self, path: str, params: dict = None) -> dict:
        url = f"{self.BASE}/{path}"
        time.sleep(random.uniform(0.5, 1.5))  # polite delay
        r = requests.get(url, params=params or {}, headers=self.HEADERS, timeout=15)
        r.raise_for_status()
        return r.json()

    def get_trending_hashtags(self, region: str = "US", period: int = 7, limit: int = 50) -> list[dict]:
        """
        Fetch trending hashtags from Creative Center.
        period: 7 (week) or 30 (month)
        """
        try:
            data = self._get("popular_trend/hashtag/list", {
                "period": period,
                "region": region,
                "limit": limit,
                "page": 1,
                "sort_by": "popular",
            })
            hashtags = []
            for item in data.get("data", {}).get("list", []):
                hashtags.append({
                    "platform": "tiktok",
                    "type": "hashtag",
                    "name": item.get("hashtag_name", ""),
                    "view_count": item.get("publish_cnt", 0),
                    "video_count": item.get("video_cnt", 0),
                    "trend_score": item.get("rank", 0),
                    "region": region,
                })
            return hashtags
        except Exception as e:
            print(f"  [TikTok CC] Hashtag fetch failed: {e}")
            return []

    def get_trending_keywords(self, region: str = "US", period: int = 7, limit: int = 50) -> list[dict]:
        """Fetch trending search keywords."""
        try:
            data = self._get("popular_trend/keyword/list", {
                "period": period,
                "region": region,
                "limit": limit,
                "page": 1,
                "sort_by": "popular",
            })
            keywords = []
            for item in data.get("data", {}).get("list", []):
                keywords.append({
                    "platform": "tiktok",
                    "type": "keyword",
                    "name": item.get("keyword_name", ""),
                    "search_count": item.get("search_cnt", 0),
                    "trend_score": item.get("rank", 0),
                    "region": region,
                })
            return keywords
        except Exception as e:
            print(f"  [TikTok CC] Keyword fetch failed: {e}")
            return []

    def get_industry_trends(self, industry_id: int = 0, region: str = "US") -> list[dict]:
        """
        Get trends by industry vertical.
        industry_id=0 → All industries
        Common IDs: 0=All, 1=Tech, 2=Gaming, 3=Fashion, 4=Food, 5=Travel
        """
        try:
            data = self._get("industry/list/keyword", {
                "industry_id": industry_id,
                "region": region,
                "period": 7,
            })
            items = []
            for item in data.get("data", {}).get("list", []):
                items.append({
                    "platform": "tiktok",
                    "type": "industry_keyword",
                    "name": item.get("keyword", ""),
                    "industry": item.get("industry_name", ""),
                    "growth_rate": item.get("growth_rate", 0),
                    "region": region,
                })
            return items
        except Exception as e:
            print(f"  [TikTok CC] Industry trend fetch failed: {e}")
            return []

    def to_dataframe(self, items: list[dict]) -> pd.DataFrame:
        return pd.DataFrame(items)


# ─── Source 2: TikTokApi (deeper scraping, needs Playwright) ─────────────────

class TikTokDeepScraper:
    """
    Uses the unofficial TikTokApi library to get video-level trend data.
    Requires: pip install TikTokApi && python -m playwright install chromium

    NOTE: TikTok actively fights scraping — this may need ms_token refresh.
    Get ms_token from your browser cookies on tiktok.com (F12 → Application → Cookies).
    """

    def __init__(self, ms_token: str = None):
        self.ms_token = ms_token
        self._api = None

    async def _init_api(self):
        """Lazy-init TikTokApi (async)."""
        if self._api is None:
            try:
                from TikTokApi import TikTokApi
                self._api = TikTokApi()
                await self._api.create_sessions(
                    ms_tokens=[self.ms_token] if self.ms_token else [],
                    num_sessions=1,
                    sleep_after=3,
                    headless=True,
                )
            except ImportError:
                raise RuntimeError("Install TikTokApi: pip install TikTokApi && python -m playwright install chromium")

    async def get_trending_videos(self, count: int = 30) -> list[dict]:
        """Fetch currently trending TikTok videos."""
        await self._init_api()
        videos = []
        async for video in self._api.trending.videos(count=count):
            info = video.as_dict
            author = info.get("author", {})
            stats = info.get("stats", {})
            videos.append({
                "platform": "tiktok",
                "id": info.get("id", ""),
                "description": info.get("desc", "")[:200],
                "author": author.get("uniqueId", ""),
                "author_followers": info.get("authorStats", {}).get("followerCount", 0),
                "hashtags": " ".join(
                    f"#{t['hashtagName']}" for t in info.get("challenges", [])[:8]
                ),
                "music": info.get("music", {}).get("title", ""),
                "view_count": stats.get("playCount", 0),
                "like_count": stats.get("diggCount", 0),
                "comment_count": stats.get("commentCount", 0),
                "share_count": stats.get("shareCount", 0),
                "create_time": info.get("createTime", 0),
            })
        return videos

    async def get_hashtag_videos(self, hashtag: str, count: int = 20) -> list[dict]:
        """Get top videos for a specific hashtag."""
        await self._init_api()
        tag = self._api.hashtag(name=hashtag)
        videos = []
        async for video in tag.videos(count=count):
            info = video.as_dict
            stats = info.get("stats", {})
            videos.append({
                "platform": "tiktok",
                "hashtag": hashtag,
                "id": info.get("id", ""),
                "description": info.get("desc", "")[:200],
                "author": info.get("author", {}).get("uniqueId", ""),
                "view_count": stats.get("playCount", 0),
                "like_count": stats.get("diggCount", 0),
            })
        return videos

    async def close(self):
        if self._api:
            await self._api.close_sessions()
