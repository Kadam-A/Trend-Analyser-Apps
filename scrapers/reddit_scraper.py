"""
Reddit Trend Scraper
Uses the official Reddit API via praw (read-only).

Register a free app at https://www.reddit.com/prefs/apps (type: script).
Required env vars: REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET
Optional env var:  REDDIT_USER_AGENT (default: TrendAnalyserApp/1.0)
"""

import time
import random
import pandas as pd

TARGET_SUBREDDITS = [
    "productivity", "selfimprovement", "findanapp", "SomethingIMade",
    "Entrepreneur", "nocode", "AppIdeas", "artificial", "ChatGPT",
]

PROBLEM_PHRASES = [
    "is there an app",
    "looking for an app",
    "how do you manage",
    "I wish",
    "anyone else hate",
    "switched from",
    "I hate that",
]


class RedditScraper:
    def __init__(self, client_id: str, client_secret: str, user_agent: str):
        import praw
        self.reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
            ratelimit_seconds=1,
        )
        self.reddit.read_only = True

    def get_trending_subreddits(self, limit: int = 25) -> list[dict]:
        """Fetch popular subreddits as a broad community interest signal."""
        try:
            items = []
            for sub in self.reddit.subreddits.popular(limit=limit):
                items.append({
                    "platform": "reddit",
                    "source_type": "reddit_trend",
                    "name": sub.display_name,
                    "title": sub.title,
                    "view_count": sub.subscribers,
                    "description_snippet": (sub.public_description or "")[:150],
                    "subreddit": sub.display_name,
                })
            return items
        except Exception as e:
            print(f"  [Reddit] Trending subreddits failed: {e}")
            return []

    def get_problem_posts(
        self, subreddits: list[str] = None, limit_per_sub: int = 20
    ) -> list[dict]:
        """
        Search target subreddits for posts signalling unmet needs.
        Deduped by submission ID across all phrase × subreddit combinations.
        """
        subreddits = subreddits or TARGET_SUBREDDITS
        seen_ids: set[str] = set()
        items = []

        for sub_name in subreddits:
            try:
                sub = self.reddit.subreddit(sub_name)
                for phrase in PROBLEM_PHRASES:
                    try:
                        for submission in sub.search(
                            phrase, sort="top", time_filter="month", limit=limit_per_sub
                        ):
                            if submission.id in seen_ids:
                                continue
                            seen_ids.add(submission.id)
                            items.append({
                                "platform": "reddit",
                                "source_type": "reddit_problem",
                                "title": submission.title,
                                "subreddit": sub_name,
                                "view_count": submission.score,
                                "num_comments": submission.num_comments,
                                "description_snippet": (submission.selftext or "")[:150],
                                "created_utc": submission.created_utc,
                                "permalink": f"https://reddit.com{submission.permalink}",
                            })
                    except Exception as e:
                        print(f"  [Reddit] Search '{phrase}' in r/{sub_name} failed: {e}")
                time.sleep(random.uniform(0.5, 1.0))
            except Exception as e:
                print(f"  [Reddit] r/{sub_name} failed: {e}")

        return items

    def to_dataframe(self, items: list[dict]) -> pd.DataFrame:
        return pd.DataFrame(items)
