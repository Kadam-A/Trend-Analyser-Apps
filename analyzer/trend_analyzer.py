"""
Trend Analyzer
Uses OpenAI gpt-4o-mini to:
  1. Cluster raw trend data into coherent topic groups
  2. Score niches by opportunity (volume × engagement × novelty)
  3. Generate concrete app ideas with market rationale
"""

import os
import json
import openai
import pandas as pd
from collections import Counter


class TrendAnalyzer:
    MODEL = "gpt-4o-mini"

    def __init__(self, api_key: str = None, max_rows: int = 80):
        self.client = openai.OpenAI(api_key=api_key or os.environ["OPENAI_API_KEY"])
        self.max_rows = max_rows

    # ── helpers ───────────────────────────────────────────────────────────────

    def _summarize_df(self, df: pd.DataFrame, max_rows: int = 80) -> str:
        """Convert a DataFrame to a compact text summary for the LLM."""
        if df.empty:
            return "No data."
        cols = [c for c in ["platform", "source", "title", "description", "name", "category",
                             "tags", "hashtags", "keyword", "subreddit", "view_count",
                             "like_count", "trend_score", "growth_rate", "score"] if c in df.columns]
        total = len(df)

        # Sort by engagement so the LLM sees the highest-signal items, not just
        # the first N rows (which would bias toward whichever source was scraped first).
        sort_col = next(
            (c for c in ["view_count", "trend_score", "search_count", "score"] if c in df.columns),
            None,
        )
        sorted_df = df.sort_values(sort_col, ascending=False) if sort_col else df
        subset = sorted_df[cols].head(max_rows)

        if total > max_rows:
            print(f"  [Analyzer] {total} rows in dataset → sending top {max_rows} to LLM "
                  f"(use --max-rows to change)")
        else:
            print(f"  [Analyzer] Sending all {total} rows to LLM")

        rows = []
        for _, row in subset.iterrows():
            parts = [f"{k}={v}" for k, v in row.items() if pd.notna(v) and str(v).strip()]
            rows.append(" | ".join(parts))
        return "\n".join(rows)

    # ── public methods ────────────────────────────────────────────────────────

    def cluster_topics(self, df: pd.DataFrame) -> dict:
        """
        Ask the LLM to group raw trend items into 6–10 coherent topic clusters.
        Returns a dict: { "clusters": [...] }
        """
        summary = self._summarize_df(df, self.max_rows)
        prompt = f"""
You are a trend analyst. Below is raw trending content data from YouTube, TikTok, and Reddit.

The `source` field tells you where each item came from. Use it to interpret signals correctly across two dimensions:

Market size (reach/volume, strongest → weakest):
  tiktok_hashtag > youtube_trending > tiktok_deep > youtube_category > tiktok_keyword > tiktok_industry > youtube_keyword > reddit_trend > reddit_problem

Pain point confidence (how validated the need is, strongest → weakest):
  reddit_problem > reddit_trend > youtube_keyword > tiktok_keyword > youtube_category > tiktok_hashtag > youtube_trending

A tiktok_hashtag with 50M views signals a large audience; a reddit_problem post with 500 upvotes signals a specific unmet need. Both matter — use market size to estimate audience, use pain point confidence to assess whether demand is real. When clustering, treat reddit_problem items as evidence of genuine problems, not as popularity signals.

DATA:
{summary}

Group these items into 6–10 coherent topic clusters (e.g. "AI productivity tools", "fitness & wellness", "personal finance").
For each cluster: give it a descriptive name, list the top 5 representative items, estimate the aggregate interest level (Low/Medium/High/Viral), and note whether any reddit_problem posts appear in the cluster.

Respond ONLY as valid JSON:
{{
  "clusters": [
    {{
      "name": "cluster name",
      "interest_level": "High",
      "items": ["item1", "item2", "item3", "item4", "item5"],
      "why_trending": "one sentence explanation",
      "has_reddit_pain_signal": true
    }}
  ]
}}
"""
        msg = self.client.chat.completions.create(
            model=self.MODEL,
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = msg.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())

    def score_niches(self, clusters: dict, df: pd.DataFrame) -> list[dict]:
        """
        Score each cluster for app-building opportunity.
        Returns list of dicts sorted by opportunity score.
        """
        cluster_list = clusters.get("clusters", [])
        summary = json.dumps(cluster_list, indent=2)

        avg_views = int(df["view_count"].mean()) if "view_count" in df.columns else 0
        top_views = int(df["view_count"].max()) if "view_count" in df.columns else 0

        prompt = f"""
You are a micro-SaaS opportunity analyst. Evaluate these trend clusters for app-building potential.

CLUSTERS:
{summary}

CONTEXT: Average view count={avg_views:,}, Top view count={top_views:,}

For each cluster, score these dimensions (1–10):
- market_size: size of the addressable audience
- pain_point_clarity: how obvious the unmet need is (weight `has_reddit_pain_signal: true` clusters higher here)
- monetization_ease: how naturally it converts to paid features
- competition_level: 1=blue ocean, 10=saturated (lower is better for us)
- build_feasibility: how quickly a solo dev could ship v1

Compute: opportunity_score = (market_size + pain_point_clarity + monetization_ease + (10 - competition_level) + build_feasibility) / 5

Respond ONLY as valid JSON:
{{
  "scored_niches": [
    {{
      "cluster": "cluster name",
      "market_size": 7,
      "pain_point_clarity": 8,
      "monetization_ease": 6,
      "competition_level": 4,
      "build_feasibility": 8,
      "opportunity_score": 7.8,
      "one_line_pitch": "brief pitch"
    }}
  ]
}}
"""
        msg = self.client.chat.completions.create(
            model=self.MODEL,
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = msg.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw.strip())
        niches = data.get("scored_niches", [])
        return sorted(niches, key=lambda x: x.get("opportunity_score", 0), reverse=True)

    def generate_app_ideas(self, top_niches: list[dict], n_ideas: int = 3) -> dict:
        """
        Generate concrete app ideas for the top N niches.
        Returns a dict with 'app_ideas' and optional 'opportunistic_signals'.
        """
        niches_text = json.dumps(top_niches[:5], indent=2)
        prompt = f"""
You are a product strategist specializing in micro-SaaS. Based on these high-opportunity trend niches:

{niches_text}

Generate {n_ideas} concrete, buildable app ideas. Each idea should be:
- Specific (not generic)
- Grounded in the trend data
- Achievable by a solo developer in 4–8 weeks
- Have a clear monetization model

Generate ideas in TWO modes:
1. net_new: a new app built around a trending niche that doesn't exist yet
2. llm_augmented: an existing app category (calorie trackers, habit trackers, journaling, budgeting, flashcards, recipe apps, etc.) where adding an LLM layer meaningfully changes the experience — e.g. Cal AI = food photo recognition + calorie tracking, Notion AI = writing assistance + notes, Duolingo = conversational AI + language learning

If any niches have `has_reddit_pain_signal: true`, weight those heavily — they represent validated real demand. Prefer llm_augmented ideas for niches with reddit pain signals, since an existing category with a real unmet need is often the highest-opportunity angle.

Respond ONLY as valid JSON:
{{
  "app_ideas": [
    {{
      "name": "App Name",
      "tagline": "one-line description",
      "idea_type": "net_new or llm_augmented",
      "base_app_category": "only if llm_augmented — e.g. calorie tracker, habit tracker",
      "target_niche": "which cluster this serves",
      "problem": "specific problem it solves",
      "core_features": ["feature1", "feature2", "feature3"],
      "monetization": "e.g. $9/mo subscription, freemium, one-time purchase",
      "mvp_scope": "what the simplest shippable version looks like",
      "trend_signal": "specific trend data point that validates this",
      "opportunity_score": 8.2
    }}
  ],
  "opportunistic_signals": [
    {{
      "signal": "short description of the signal",
      "evidence": "specific data points from the trend data",
      "action": "what to build or investigate"
    }}
  ]
}}

Only include opportunistic_signals if the data genuinely shows one or more of:
- A keyword or hashtag growing unusually fast (velocity, not just volume)
- A pain point complained about repeatedly across multiple reddit_problem posts or video descriptions
- A category trending on TikTok with almost no dedicated apps in the App Store
- An existing popular app with consistently complained-about missing features

If none of these apply, return an empty opportunistic_signals array. Do not fabricate signals.
"""
        msg = self.client.chat.completions.create(
            model=self.MODEL,
            max_tokens=2500,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = msg.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())

    def full_analysis(self, df: pd.DataFrame) -> dict:
        """
        Run the complete pipeline: cluster → score → generate ideas.
        Returns a dict with all results.
        """
        print("  [Analyzer] Clustering topics...")
        clusters = self.cluster_topics(df)

        print("  [Analyzer] Scoring niches...")
        scored = self.score_niches(clusters, df)

        print("  [Analyzer] Generating app ideas...")
        ideas_data = self.generate_app_ideas(scored)

        return {
            "clusters": clusters.get("clusters", []),
            "scored_niches": scored,
            "app_ideas": ideas_data.get("app_ideas", []),
            "opportunistic_signals": ideas_data.get("opportunistic_signals", []),
        }
