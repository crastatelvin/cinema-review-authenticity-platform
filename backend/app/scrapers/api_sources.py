from __future__ import annotations

import asyncio

import asyncpraw
import httpx

from app.core.config import settings
from app.scrapers.base import BaseReviewSource, NormalizedReview


class TMDBSource(BaseReviewSource):
    platform = "tmdb"

    async def _search_movie_id(self, query: str) -> int | None:
        url = "https://api.themoviedb.org/3/search/movie"
        params = {"api_key": settings.tmdb_api_key, "query": query}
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
        if not settings.tmdb_api_key:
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
                params = {"api_key": settings.tmdb_api_key, "page": page}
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

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not settings.omdb_api_key:
            return []
        # OMDb returns aggregate ratings, not user review text. Never
        # synthesize pseudo-review text from them (P0-06); record the
        # provider ratings as baseline metadata instead.
        url = "https://www.omdbapi.com/"
        params = {"apikey": settings.omdb_api_key, "t": query}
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
        if not settings.reddit_client_id or not settings.reddit_client_secret:
            return []
        reddit = asyncpraw.Reddit(
            client_id=settings.reddit_client_id,
            client_secret=settings.reddit_client_secret,
            user_agent=settings.reddit_user_agent,
        )
        reviews: list[NormalizedReview] = []
        seen_urls: set[str] = set()
        try:
            for sub in self.subreddits:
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
                )
            )


def datetime_from_epoch(value: float | int | None):
    from datetime import datetime, timezone

    if value is None:
        return None
    return datetime.fromtimestamp(float(value), tz=timezone.utc)
