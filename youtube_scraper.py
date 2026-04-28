"""
YouTube Trend Scraper
Uses the official YouTube Data API v3.
Get your free API key: https://console.cloud.google.com/ → Enable YouTube Data API v3
"""

import requests
import pandas as pd
from datetime import datetime, timedelta, timezone


CATEGORY_MAP = {
    "1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music",
    "15": "Pets & Animals", "17": "Sports", "19": "Travel & Events",
    "20": "Gaming", "22": "People & Blogs", "23": "Comedy",
    "24": "Entertainment", "25": "News & Politics", "26": "Howto & Style",
    "27": "Education", "28": "Science & Technology", "29": "Nonprofits & Activism"
}


class YouTubeTrendScraper:
    BASE_URL = "https://www.googleapis.com/youtube/v3"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _get(self, endpoint: str, params: dict) -> dict:
        params["key"] = self.api_key
        r = requests.get(f"{self.BASE_URL}/{endpoint}", params=params, timeout=10)
        r.raise_for_status()
        return r.json()

    def get_trending_videos(self, region_code: str = "US", max_results: int = 50) -> list[dict]:
        """Fetch the most popular videos across all categories."""
        data = self._get("videos", {
            "part": "snippet,statistics,contentDetails",
            "chart": "mostPopular",
            "regionCode": region_code,
            "maxResults": min(max_results, 50),
        })

        videos = []
        for item in data.get("items", []):
            snip = item.get("snippet", {})
            stats = item.get("statistics", {})
            cat_id = snip.get("categoryId", "")
            videos.append({
                "platform": "youtube",
                "id": item["id"],
                "title": snip.get("title", ""),
                "channel": snip.get("channelTitle", ""),
                "category": CATEGORY_MAP.get(cat_id, f"Category {cat_id}"),
                "tags": ", ".join(snip.get("tags", [])[:10]),
                "published_at": snip.get("publishedAt", ""),
                "view_count": int(stats.get("viewCount", 0)),
                "like_count": int(stats.get("likeCount", 0)),
                "comment_count": int(stats.get("commentCount", 0)),
                "description_snippet": snip.get("description", "")[:150],
            })
        return videos

    def get_trending_by_category(self, region_code: str = "US") -> list[dict]:
        """Fetch trending videos broken down per category."""
        all_videos = []
        for cat_id in ["20", "24", "28", "10", "22", "27"]:  # high-signal categories
            try:
                data = self._get("videos", {
                    "part": "snippet,statistics",
                    "chart": "mostPopular",
                    "regionCode": region_code,
                    "videoCategoryId": cat_id,
                    "maxResults": 10,
                })
                for item in data.get("items", []):
                    snip = item.get("snippet", {})
                    stats = item.get("statistics", {})
                    all_videos.append({
                        "platform": "youtube",
                        "id": item["id"],
                        "title": snip.get("title", ""),
                        "channel": snip.get("channelTitle", ""),
                        "category": CATEGORY_MAP.get(cat_id, cat_id),
                        "tags": ", ".join(snip.get("tags", [])[:8]),
                        "view_count": int(stats.get("viewCount", 0)),
                        "like_count": int(stats.get("likeCount", 0)),
                        "comment_count": int(stats.get("commentCount", 0)),
                    })
            except Exception as e:
                print(f"  [YouTube] Category {cat_id} failed: {e}")
        return all_videos

    def search_keyword_trends(self, keywords: list[str], days_back: int = 30) -> list[dict]:
        """Search recent high-view videos for given keywords."""
        since = (datetime.now(timezone.utc) - timedelta(days=days_back)).strftime("%Y-%m-%dT%H:%M:%SZ")
        results = []
        for kw in keywords:
            try:
                data = self._get("search", {
                    "part": "snippet",
                    "q": kw,
                    "type": "video",
                    "order": "viewCount",
                    "publishedAfter": since,
                    "maxResults": 10,
                })
                for item in data.get("items", []):
                    snip = item.get("snippet", {})
                    results.append({
                        "platform": "youtube",
                        "keyword": kw,
                        "id": item["id"].get("videoId", ""),
                        "title": snip.get("title", ""),
                        "channel": snip.get("channelTitle", ""),
                        "published_at": snip.get("publishedAt", ""),
                    })
            except Exception as e:
                print(f"  [YouTube] Keyword '{kw}' failed: {e}")
        return results

    def to_dataframe(self, videos: list[dict]) -> pd.DataFrame:
        return pd.DataFrame(videos)
