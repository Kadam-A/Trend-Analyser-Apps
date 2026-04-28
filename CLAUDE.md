# Trend → App Idea Engine

## What this project does

Scrapes trending content from YouTube and TikTok, runs it through Claude to find patterns, and outputs ranked app ideas based on what people are actually interested in right now.

The goal is to remove the guesswork from micro-SaaS ideation — instead of brainstorming in a vacuum, we let real trend data tell us what niches are gaining momentum, then use AI to identify which of those niches have the best opportunity for a solo developer to build something useful and monetisable.

## How it works

1. **Scrape** trending videos, hashtags, and keywords from YouTube (official Data API v3) and TikTok (Creative Center public API + optional TikTokApi deep scrape)
2. **Analyze** the raw data with Claude — cluster items into topic niches, score each niche on market size / pain clarity / monetization ease / competition / build feasibility
3. **Generate** concrete app ideas grounded in the trend data, each with a defined MVP scope, monetization model, and the specific trend signal that validates it
4. **Visualize** everything in a Streamlit dashboard with charts and CSV export

## What to look for when generating ideas

The primary output is app ideas, but the analyzer should think in two modes:

**1. Net-new apps** — something that doesn't exist yet, built around a trending niche.

**2. LLM-augmented versions of existing apps** — this is often the higher-opportunity angle. Look for established app categories (calorie trackers, habit trackers, study tools, journaling, budgeting, flashcards, recipe apps, etc.) where adding an LLM layer would meaningfully change the experience. Real examples of this pattern: Cal AI added food photo recognition to calorie tracking, Notion AI added writing assistance to notes, Duolingo added conversational practice. The trend data should inform *which* existing categories are surging in interest right now, making them ripe for an AI-native competitor or feature wedge.

When scoring and generating ideas, always consider both modes and explicitly label which type each idea is.

**Extra signals to surface if noticed** — these are optional but valuable if the data shows them:
- A keyword or hashtag growing unusually fast week-over-week (velocity, not just volume)
- A pain point being complained about repeatedly across comments or video descriptions
- A category that's trending on TikTok but has almost no dedicated apps in the App Store
- An existing popular app with consistently bad reviews around one specific missing feature

Surface these as a separate "opportunistic signals" section if they appear in the data. Don't force it if they're not there.

## TODO for Claude Code

The current architecture (`analyzer/trend_analyzer.py`) does not implement any of the above. The prompts in `cluster_topics`, `score_niches`, and `generate_app_ideas` need to be updated to:
- Explicitly prompt for LLM-augmentation opportunities alongside net-new ideas
- Label each generated idea as `net_new` or `llm_augmented` with a `base_app_category` field when relevant
- Add an optional `opportunistic_signals` pass after the main analysis if the data supports it

## Key design decisions

- TikTok Creative Center is the no-auth starting point for TikTok data; TikTokApi (Playwright-based) is optional for video-level detail
- Claude does the heavy lifting on pattern recognition — raw data goes in, structured JSON (clusters → scores → ideas) comes out
- Analysis is a 3-stage pipeline so each stage can be tested or swapped independently
- Output is always exported to `exports/` as CSV + JSON so the dashboard and other tools can consume it without re-running scrapes