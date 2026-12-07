from __future__ import annotations

from typing import Iterable

try:  # selectolax >= 1.0: Modest backend removed, Lexbor is the public parser.
    from selectolax.lexbor import LexborHTMLParser as HTMLParser
except ImportError:  # selectolax < 1.0
    from selectolax.parser import HTMLParser

from app.core.config import settings
from app.scrapers.base import BaseReviewSource, NormalizedReview


class ScrapedSource(BaseReviewSource):
    allowed_domains: tuple[str, ...] = tuple()
    selectors: tuple[str, ...] = tuple()
    last_snapshot_hash: str | None = None

    async def fetch_html(self, url: str) -> str:
        if not await self.can_fetch(url):
            return ""
        # Renderer tier (P1-28): http by default, playwright when configured.
        from app.renderer.backends import get_backend

        page = await get_backend().fetch(url)
        self.last_snapshot_hash = page.snapshot_hash
        return page.html

    def parse_candidates(self, html: str) -> list[str]:
        tree = HTMLParser(html)
        values: list[str] = []
        for sel in self.selectors:
            for node in tree.css(sel):
                text = self.normalize_text(node.text())
                if len(text) >= 40:
                    values.append(text)
        if not values:
            # Generic fallback for semi-structured article/review pages.
            for node in tree.css("p"):
                text = self.normalize_text(node.text())
                if len(text) >= 80:
                    values.append(text)
        deduped = list(dict.fromkeys(values))
        return deduped[:100]

    @staticmethod
    def _walk_json(node):
        if isinstance(node, dict):
            yield node
            for value in node.values():
                yield from ScrapedSource._walk_json(value)
        elif isinstance(node, list):
            for item in node:
                yield from ScrapedSource._walk_json(item)

    def extract_json_ld_reviews(self, html: str, url: str) -> list[NormalizedReview]:
        """Reviews from schema.org JSON-LD (P1-13): body, rating, date, author."""
        import json as _json
        import re as _re

        rows: list[NormalizedReview] = []
        for block in _re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, _re.S | _re.I):
            try:
                data = _json.loads(block)
            except ValueError:
                continue
            for node in self._walk_json(data):
                if str(node.get("@type", "")).lower() != "review":
                    continue
                rating_obj = node.get("reviewRating")
                rating = rating_obj.get("ratingValue") if isinstance(rating_obj, dict) else None
                author = node.get("author")
                author_name = author.get("name") if isinstance(author, dict) else author
                text = self.normalize_text(node.get("reviewBody") or "")
                if len(text) < 20:
                    continue
                try:
                    rating_value = float(rating) if rating is not None else None
                except (TypeError, ValueError):
                    rating_value = None
                rows.append(
                    NormalizedReview(
                        platform=self.platform,
                        text=text,
                        rating=rating_value,
                        rating_scale="10" if rating_value is not None else None,
                        author=str(author_name) if author_name else None,
                        source_url=url,
                        posted_at=self.parse_dt(node.get("datePublished")),
                        raw_hash=getattr(self, "last_snapshot_hash", None),
                    )
                )
        return rows

    async def fetch_reviews_json_first(self, query: str) -> list[NormalizedReview]:
        """Gates + fetch, JSON-LD reviews preferred over DOM text (P1-13)."""
        if not settings.enable_scraped_sources:
            return []
        if not query.startswith("http"):
            return []
        if self.allowed_domains and not any(domain in query for domain in self.allowed_domains):
            return []
        html = await self.fetch_html(query)
        if not html:
            return []
        rows = self.extract_json_ld_reviews(html, query)
        if rows:
            return rows
        return [
            NormalizedReview(
                platform=self.platform, text=text, source_url=query, raw_hash=self.last_snapshot_hash
            )
            for text in self.parse_candidates(html)
        ]

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not settings.enable_scraped_sources:
            return []
        if not query.startswith("http"):
            return []
        if self.allowed_domains and not any(domain in query for domain in self.allowed_domains):
            return []
        html = await self.fetch_html(query)
        if not html:
            return []
        return [
            NormalizedReview(
                platform=self.platform,
                text=text,
                source_url=query,
                raw_hash=self.last_snapshot_hash,
            )
            for text in self.parse_candidates(html)
        ]


class GenericReviewPageSource(ScrapedSource):
    platform = "generic_web"
    allowed_domains = tuple()
    selectors = ("article p", ".review p", ".comment p", "main p", "p")

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not settings.enable_scraped_sources or not query.startswith("http"):
            return []
        # User explicitly supplied this URL, so we allow a best-effort parse even
        # when robots rules are restrictive for generic crawling. Fetched via
        # the renderer tier (P1-28) so JS-rendered pages work when configured.
        from app.renderer.backends import get_backend

        page = await get_backend().fetch(query)
        self.last_snapshot_hash = page.snapshot_hash
        html = page.html
        if not html:
            return []
        rows = [
            NormalizedReview(
                platform=self.platform, text=text, source_url=query, raw_hash=self.last_snapshot_hash
            )
            for text in self.parse_candidates(html)
        ]
        return rows[:120]


class IMDBSource(ScrapedSource):
    """IMDb reviews are licence-gated (P1-11): IMDb's terms bar scraping
    and it offers no public review API, so collection happens only via
    a configured research corpus or an explicit licensed mode. In the
    default disabled mode this fails soft with a ``coverage_note`` that
    the executor surfaces as a skipped source — never a silent gap and
    never an exception.
    """

    platform = "imdb"
    allowed_domains = ("imdb.com",)
    selectors = ('[data-testid="review-container"] .ipc-html-content-inner-div', ".text.show-more__control")

    def __init__(self) -> None:
        self.coverage_note: str | None = None

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        mode = settings.imdb_reviews_mode
        if mode == "corpus":
            return self._fetch_corpus(query)
        if mode == "licensed":
            # Only reachable when an operator has recorded a licence in
            # IMDB_REVIEWS_MODE; uses the permitted-page fetch path.
            return await super().fetch_reviews(query)
        self.coverage_note = (
            "IMDb reviews not collected: no licence or research corpus "
            "configured (IMDB_REVIEWS_MODE=disabled)"
        )
        return []

    def _fetch_corpus(self, query: str) -> list[NormalizedReview]:
        import csv
        import re as _re
        from pathlib import Path

        path = Path(settings.imdb_corpus_path or "")
        if not settings.imdb_corpus_path or not path.exists():
            self.coverage_note = f"IMDb corpus not found at {settings.imdb_corpus_path!r}"
            return []
        imdb_match = _re.search(r"tt\d{7,8}", query)
        wanted_id = imdb_match.group(0) if imdb_match else None
        rows: list[NormalizedReview] = []
        with path.open(newline="", encoding="utf-8") as handle:
            for record in csv.DictReader(handle):
                if wanted_id:
                    if (record.get("imdb_id") or "").strip() != wanted_id:
                        continue
                elif (record.get("title") or "").strip().lower() != query.strip().lower():
                    continue
                text = self.normalize_text(record.get("review_text") or "")
                if len(text) < 20:
                    continue
                try:
                    rating = float(record["rating"]) if record.get("rating") else None
                except ValueError:
                    rating = None
                rows.append(
                    NormalizedReview(
                        platform=self.platform,
                        text=text,
                        rating=rating,
                        rating_scale="10",
                        author=record.get("author") or None,
                        posted_at=self.parse_dt(record.get("date")),
                        source_url=record.get("url") or f"corpus://imdb/{record.get('imdb_id') or record.get('title')}",
                    )
                )
        if not rows:
            self.coverage_note = f"No IMDb corpus rows matched {query!r}"
        return rows


class RottenTomatoesSource(ScrapedSource):
    platform = "rotten_tomatoes"
    allowed_domains = ("rottentomatoes.com",)
    selectors = ('[data-qa="review-quote"]', ".review-text", ".audience-reviews__review")


class MetacriticSource(ScrapedSource):
    platform = "metacritic"
    allowed_domains = ("metacritic.com",)
    selectors = (".c-siteReview_quote", ".c-pageProductReviews_row .c-siteReview", ".review_body")


class LetterboxdSource(ScrapedSource):
    platform = "letterboxd"
    allowed_domains = ("letterboxd.com",)
    selectors = (".review .body-text", ".film-detail-content .body-text", ".review .js-review-body")


class BookMyShowSource(ScrapedSource):
    """BookMyShow reviews (P1-12), behind the compliance flag.

    Access posture: the public site is bot-protected and client-rendered
    (measured 403 challenge, plan §7.5), so this adapter is DISABLED by
    default and the planner keeps BMS partner-gated (P1-30). When an
    operator enables scraped sources for a *permitted* page (partner
    feed URL or user-supplied URL), extraction order is: JSON-LD
    ``Review`` objects -> embedded ``__NEXT_DATA__`` JSON -> DOM
    selectors. JSON first: far more stable than scraping class names.
    """

    platform = "bookmyshow"
    allowed_domains = ("bookmyshow.com",)
    selectors = (".review-text", '[data-testid="review-text"]', ".styles__ReviewText")

    def __init__(self) -> None:
        self.coverage_note: str | None = None

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        if not settings.enable_scraped_sources:
            self.coverage_note = (
                "BookMyShow disabled: partner access pending and scraped "
                "sources off (ENABLE_SCRAPED_SOURCES=false)"
            )
            return []
        if not query.startswith("http"):
            self.coverage_note = "BookMyShow requires a permitted movie-page URL"
            return []
        if self.allowed_domains and not any(d in query for d in self.allowed_domains):
            return []
        html = await self.fetch_html(query)
        if not html:
            self.coverage_note = "BookMyShow page not fetched (robots or network)"
            return []
        rows = self._extract_json_ld(html, query) or self._extract_next_data(html, query)
        if not rows:
            rows = [
                NormalizedReview(platform=self.platform, text=text, source_url=query)
                for text in self.parse_candidates(html)
            ]
        if not rows:
            self.coverage_note = "BookMyShow page fetched but no reviews parsed (JS-rendered or challenged)"
        return rows

    def _review_from_fields(self, body, rating, date, author, url) -> NormalizedReview | None:
        text = self.normalize_text(body or "")
        if len(text) < 20:
            return None
        try:
            rating_value = float(rating) if rating is not None else None
        except (TypeError, ValueError):
            rating_value = None
        return NormalizedReview(
            platform=self.platform,
            text=text,
            rating=rating_value,
            rating_scale="10" if rating_value is not None else None,
            author=str(author) if author else None,
            source_url=url,
            raw_hash=getattr(self, "last_snapshot_hash", None),
        )

    def _extract_json_ld(self, html: str, url: str) -> list[NormalizedReview]:
        # Shared JSON-LD walker lives on ScrapedSource (P1-13).
        return self.extract_json_ld_reviews(html, url)

    def _extract_next_data(self, html: str, url: str) -> list[NormalizedReview]:
        import json as _json
        import re as _re

        match = _re.search(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, _re.S | _re.I)
        if not match:
            return []
        try:
            data = _json.loads(match.group(1))
        except ValueError:
            return []
        rows: list[NormalizedReview] = []
        for node in self._walk_json(data):
            body = node.get("reviewBody") or node.get("reviewText") or node.get("userReview")
            if not isinstance(body, str):
                continue
            rating = node.get("rating", node.get("starRating", node.get("ratingValue")))
            date = node.get("datePublished") or node.get("date") or node.get("createdAt")
            author = node.get("author") or node.get("userName") or node.get("user")
            review = self._review_from_fields(body, rating, date, author, url)
            if review:
                review.posted_at = self.parse_dt(date)
                verified = node.get("verified")
                review.verified = verified if isinstance(verified, bool) else None
                rows.append(review)
        return rows


class KoimoiSource(ScrapedSource):
    platform = "koimoi"
    allowed_domains = ("koimoi.com",)
    selectors = (".entry-content p", ".user-review p", ".review p")

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        return await self.fetch_reviews_json_first(query)


class BollywoodHungamaSource(ScrapedSource):
    platform = "bollywood_hungama"
    allowed_domains = ("bollywoodhungama.com",)
    selectors = (".userreview", ".bh-review-content p", ".review-content p")

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        return await self.fetch_reviews_json_first(query)


class TimesOfIndiaSource(ScrapedSource):
    platform = "times_of_india"
    allowed_domains = ("timesofindia.indiatimes.com",)
    selectors = (".review_content", ".Normal", ".js_tbl_row p")

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        return await self.fetch_reviews_json_first(query)
