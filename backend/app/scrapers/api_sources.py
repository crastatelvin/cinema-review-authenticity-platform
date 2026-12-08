from __future__ import annotations

import asyncio
import html
import re

import asyncpraw
import httpx

from app.core.config import settings
from app.services.quota import QuotaExhausted, get_tracker
from app.scrapers.base import BaseReviewSource, NormalizedReview


class TMDBSource(BaseReviewSource):
    platform = "tmdb"
    api_key: str | None = None  # BYOK override (executor-set, per run)

    @property
    def _key(self) -> str:
        return self.api_key or settings.tmdb_api_key

    async def _search_movie_id(self, query: str) -> int | None:
        if not get_tracker().try_acquire("tmdb"):
            raise QuotaExhausted("tmdb")
        url = "https://api.themoviedb.org/3/search/movie"
        params = {"api_key": self._key, "query": query}
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
        results = data.get("results", [])
        if not results:
            return None
        return results[0]["id"]

    # /reviews returns 20 per page; 6 pages = up to 120 reviews (P1-08).
    max_pages: int = 6

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not self._key:
            return []
        # Numeric queries are taken as TMDB movie ids (v2 runs with a
        # resolved title know the id — plan P1-08).
        movie_id = int(query) if query.isdigit() else await self._search_movie_id(query)
        if movie_id is None:
            return []
        url = f"https://api.themoviedb.org/3/movie/{movie_id}/reviews"
        rows: list[NormalizedReview] = []
        total_pages: int | None = None
        async with httpx.AsyncClient(timeout=20.0) as client:
            for page in range(1, self.max_pages + 1):
                if total_pages is not None and page > total_pages:
                    break
                if not get_tracker().try_acquire("tmdb"):
                    raise QuotaExhausted("tmdb")
                params = {"api_key": self._key, "page": page}
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                if total_pages is None:
                    total_pages = int(data.get("total_pages") or 1)
                items = data.get("results", [])
                if not items:
                    break
                for item in items:
                    content = self.normalize_text(item.get("content", ""))
                    if not content:
                        continue
                    rows.append(
                        NormalizedReview(
                            platform=self.platform,
                            text=content,
                            author=item.get("author"),
                            language=item.get("iso_639_1") or "en",
                            source_url=item.get("url"),
                            posted_at=self.parse_dt(item.get("created_at")),
                            external_id=str(item["id"]) if item.get("id") else None,
                        )
                    )
                await asyncio.sleep(self.crawl_delay_seconds)
        return rows


class OMDBSource(BaseReviewSource):
    platform = "omdb"

    def __init__(self) -> None:
        # Provider aggregate ratings are baseline metadata, not reviews
        # (P0-06). They are collected into `provider_ratings` by
        # collect_reviews and persisted with the run result.
        self.provider_ratings: dict[str, str] = {}
        self.api_key: str | None = None  # BYOK override

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not (self.api_key or settings.omdb_api_key):
            return []
        # OMDb returns aggregate ratings, not user review text. Never
        # synthesize pseudo-review text from them (P0-06); record the
        # provider ratings as baseline metadata instead.
        url = "https://www.omdbapi.com/"
        params = {"apikey": self.api_key or settings.omdb_api_key, "t": query}
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
        if data.get("Response") != "True":
            return []
        self.provider_ratings = {
            rating["Source"]: rating["Value"]
            for rating in data.get("Ratings", [])
            if rating.get("Source")
        }
        return []


class RedditSource(BaseReviewSource):
    platform = "reddit"
    client_id_override: str | None = None
    client_secret_override: str | None = None

    # Indian-cinema communities first (P1-09), general film last.
    subreddits: tuple[str, ...] = (
        "bollywood",
        "IndianCinema",
        "kollywood",
        "tollywood",
        "MalayalamMovies",
        "movies",
    )
    per_subreddit_limit: int = 10
    comments_per_submission: int = 5

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        client_id = self.client_id_override or settings.reddit_client_id
        client_secret = self.client_secret_override or settings.reddit_client_secret
        if not client_id or not client_secret:
            return []
        reddit = asyncpraw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=settings.reddit_user_agent,
        )
        reviews: list[NormalizedReview] = []
        seen_urls: set[str] = set()
        try:
            for sub in self.subreddits:
                if not get_tracker().try_acquire("reddit"):
                    raise QuotaExhausted("reddit")
                subreddit = await reddit.subreddit(sub)
                async for submission in subreddit.search(
                    query, limit=self.per_subreddit_limit, sort="relevance", time_filter="all"
                ):
                    await self._collect_submission(submission, reviews, seen_urls)
        finally:
            await reddit.close()
        return reviews

    async def _collect_submission(self, submission, reviews: list[NormalizedReview], seen_urls: set[str]) -> None:
        body = self.normalize_text(submission.title + " " + (submission.selftext or ""))
        if len(body) >= 20:
            url = f"https://reddit.com{submission.permalink}"
            if url not in seen_urls:
                seen_urls.add(url)
                reviews.append(
                    NormalizedReview(
                        platform=self.platform,
                        text=body,
                        author=str(submission.author) if submission.author else None,
                        source_url=url,
                        posted_at=datetime_from_epoch(submission.created_utc),
                        external_id=str(submission.id) if getattr(submission, "id", None) else None,
                    )
                )
        # Top-level comments are reviews too (P1-09).
        try:
            forest = await submission.comments()
            comments = forest.list()
        except Exception:
            return
        for comment in comments[: self.comments_per_submission]:
            text = self.normalize_text(getattr(comment, "body", "") or "")
            if len(text) < 20:
                continue
            url = f"https://reddit.com{comment.permalink}"
            if url in seen_urls:
                continue
            seen_urls.add(url)
            reviews.append(
                NormalizedReview(
                    platform=self.platform,
                    text=text,
                    author=str(comment.author) if getattr(comment, "author", None) else None,
                    source_url=url,
                    posted_at=datetime_from_epoch(getattr(comment, "created_utc", None)),
                    external_id=str(comment.id) if getattr(comment, "id", None) else None,
                )
            )


class YouTubeSource(BaseReviewSource):
    """Trailer/teaser comments via the YouTube Data API v3 (P1-10).

    Quota-aware: search.list costs 100 units, commentThreads.list 1.
    ``units_spent`` tracks this instance's spend against a daily
    budget guard; a watch-URL query skips search entirely.
    """

    platform = "youtube"
    search_cost = 100
    comments_cost = 1
    daily_unit_budget = 9000  # default project quota is 10,000/day
    videos_per_query = 3
    comments_per_video = 100

    def __init__(self) -> None:
        self.units_spent = 0
        self.api_key: str | None = None  # BYOK override

    @staticmethod
    def _video_id_from_url(query: str) -> str | None:
        match = re.search(r"[?&]v=([\w-]{6,})", query) or re.search(r"youtu\.be/([\w-]{6,})", query)
        return match.group(1) if match else None

    def _can_afford(self, cost: int) -> bool:
        return self.units_spent + cost <= self.daily_unit_budget

    async def _search_video_ids(self, client: httpx.AsyncClient, query: str) -> list[str]:
        if not self._can_afford(self.search_cost) or not get_tracker().try_acquire("youtube", self.search_cost):
            return []
        self.units_spent += self.search_cost
        response = await client.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "key": self.api_key or settings.youtube_api_key,
                "part": "snippet",
                "q": f"{query} trailer",
                "type": "video",
                "maxResults": self.videos_per_query,
            },
        )
        response.raise_for_status()
        data = response.json()
        return [
            item["id"]["videoId"]
            for item in data.get("items", [])
            if item.get("id", {}).get("videoId")
        ]

    async def _fetch_comments(self, client: httpx.AsyncClient, video_id: str) -> list[NormalizedReview]:
        if not self._can_afford(self.comments_cost) or not get_tracker().try_acquire("youtube", self.comments_cost):
            return []
        self.units_spent += self.comments_cost
        response = await client.get(
            "https://www.googleapis.com/youtube/v3/commentThreads",
            params={
                "key": self.api_key or settings.youtube_api_key,
                "part": "snippet",
                "videoId": video_id,
                "maxResults": self.comments_per_video,
                "order": "time",
                "textFormat": "plainText",
            },
        )
        response.raise_for_status()
        data = response.json()
        rows = []
        for item in data.get("items", []):
            snippet = item.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
            text = self.normalize_text(html.unescape(snippet.get("textDisplay", "")))
            if len(text) < 10:
                continue
            rows.append(
                NormalizedReview(
                    platform=self.platform,
                    text=text,
                    author=snippet.get("authorDisplayName"),
                    source_url=f"https://www.youtube.com/watch?v={video_id}",
                    posted_at=self.parse_dt(snippet.get("publishedAt")),
                    external_id=item.get("snippet", {}).get("topLevelComment", {}).get("id"),
                )
            )
        return rows

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not (self.api_key or settings.youtube_api_key):
            return []
        direct_id = self._video_id_from_url(query) if query.startswith("http") else None
        async with httpx.AsyncClient(timeout=20.0) as client:
            video_ids = [direct_id] if direct_id else await self._search_video_ids(client, query)
            rows: list[NormalizedReview] = []
            for video_id in video_ids:
                rows.extend(await self._fetch_comments(client, video_id))
                await asyncio.sleep(self.crawl_delay_seconds)
        return rows


def datetime_from_epoch(value: float | int | None):
    from datetime import datetime, timezone

    if value is None:
        return None
    return datetime.fromtimestamp(float(value), tz=timezone.utc)
