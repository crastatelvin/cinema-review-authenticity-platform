"""P1-09: Reddit v2 — Indian subreddits, submissions + comments as reviews."""

import asyncio

from app.scrapers import api_sources
from app.scrapers.api_sources import RedditSource

REQUESTED_SUBS: list[str] = []


class _Author:
    def __init__(self, name):
        self.name = name

    def __str__(self):
        return self.name


class _Comment:
    def __init__(self, body, permalink):
        self.body = body
        self.author = _Author("commenter")
        self.permalink = permalink
        self.created_utc = 1700000000


class _Forest:
    def __init__(self, comments):
        self._comments = comments

    def list(self):
        return self._comments


class _Submission:
    def __init__(self, sub_name, idx):
        self.title = f"Jawan discussion thread number {idx} in {sub_name}"
        self.selftext = "Detailed thoughts on the film and its box office run so far."
        self.author = _Author("poster")
        self.permalink = f"/r/{sub_name}/comments/{sub_name}{idx}/jawan_discussion/"
        self.created_utc = 1700000000
        self._sub_name = sub_name
        self._idx = idx

    async def comments(self):
        return _Forest(
            [
                _Comment(
                    f"Great point about the interval block in {self._sub_name} thread {self._idx}, agreed fully.",
                    f"{self.permalink}c{i}/",
                )
                for i in range(2)
            ]
        )


class _Subreddit:
    def __init__(self, name):
        self.name = name

    def search(self, query, sort="relevance", limit=10, time_filter="all"):
        async def gen():
            for i in range(3):
                yield _Submission(self.name, i)

        return gen()


class _FakeReddit:
    def __init__(self, **kwargs):
        pass

    async def subreddit(self, name):
        REQUESTED_SUBS.append(name)
        return _Subreddit(name)

    async def close(self):
        pass


def test_reddit_v2_collects_submissions_and_comments(monkeypatch):
    monkeypatch.setattr(api_sources.settings, "reddit_client_id", "id")
    monkeypatch.setattr(api_sources.settings, "reddit_client_secret", "secret")
    monkeypatch.setattr(api_sources.asyncpraw, "Reddit", _FakeReddit)
    REQUESTED_SUBS.clear()

    source = RedditSource()
    rows = asyncio.run(source.fetch_reviews("Jawan"))

    # All planned Indian communities + general movies were queried.
    assert set(REQUESTED_SUBS) == {
        "bollywood", "IndianCinema", "kollywood", "tollywood", "MalayalamMovies", "movies",
    }
    # 6 subs x (3 submissions + 3x2 comments) = 54 items >= 50.
    assert len(rows) >= 50, len(rows)
    assert all(r.platform == "reddit" for r in rows)
    assert all(r.posted_at is not None and r.posted_at.tzinfo is not None for r in rows)
    # No duplicate permalinks.
    urls = [r.source_url for r in rows]
    assert len(urls) == len(set(urls))
