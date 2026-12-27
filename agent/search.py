"""Finds candidate topics.

Three sources are supported:
  feeds  - the news feeds (RSS/Atom) of sites you choose. Free, no key.
  arxiv  - the newest research papers on arxiv.org. Free, no key.
  serper - Google search through serper.dev. Needs an API key and credits.
"""

import html
import random
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from itertools import zip_longest
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

from agent.config import clean_env
from agent.memory import normalize_url

# How old a result may be for each `freshness` value ("any" has no limit).
FRESHNESS_DAYS = {"day": 1, "week": 7, "month": 31, "year": 366}

SERPER_ENDPOINTS = {
    "news": ("https://google.serper.dev/news", "news"),
    "web": ("https://google.serper.dev/search", "organic"),
}
# Google's "published in the last ..." filter.
SERPER_FRESHNESS = {"day": "qdr:d", "week": "qdr:w", "month": "qdr:m", "year": "qdr:y"}

ARXIV_URL = "https://export.arxiv.org/api/query"
# arXiv asks automated clients to wait 3 seconds between requests.
ARXIV_PAUSE_SECONDS = 3

ATOM = "{http://www.w3.org/2005/Atom}"
# RSS 1.0, the older format some journals and science sites still use.
RSS1 = "{http://purl.org/rss/1.0/}"
RSS_FULL_TEXT = "{http://purl.org/rss/1.0/modules/content/}encoded"
DC_DATE = "{http://purl.org/dc/elements/1.1/}date"
FEED_HEADERS = {
    # Some sites refuse the default Python client name.
    "User-Agent": "Mozilla/5.0 (compatible; feed-reader)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8",
}
FEED_TIMEOUT_SECONDS = 15
# Feeds are read side by side, so 100+ sites take seconds instead of minutes.
FEED_WORKERS = 16
# Feeds may carry a whole article; this much is plenty for the model.
SNIPPET_LIMIT = 1500


class SearchError(Exception):
    """A source could not be reached or refused the request."""


def error_message(response):
    """The readable part of an API error response."""
    try:
        data = response.json()
    except ValueError:
        data = None
    if isinstance(data, dict):
        detail = data.get("message") or data.get("error")
        if isinstance(detail, dict):
            detail = detail.get("message")
        if detail:
            return str(detail)
    return response.text.strip()[:200] or "no details given"


def plain_text(markup):
    """Turn a piece of HTML from a feed into ordinary text."""
    text = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", markup or "")
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return " ".join(text.split())


def parse_date(text):
    """Read a feed date (RSS or Atom style). Returns None if it is unreadable."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            when = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
    if when.year < 1990:
        # Some sites write year 1 where a story has no date.
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when


def without_tracking(url):
    """Drop the utm_... tracking parameters sites add to their feed links."""
    parts = urlsplit(url)
    if "utm_" not in parts.query.lower():
        return url
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if not k.lower().startswith("utm_")]
    return urlunsplit(parts._replace(query=urlencode(kept)))


def site_name(url):
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def first_text(element, *tags):
    """The text of the first of these child tags that is present and not empty."""
    for tag in tags:
        text = element.findtext(tag)
        if text and text.strip():
            return text
    return ""


class SearchEngine:
    def __init__(self, settings, source="feeds", api_key=None, rng=None):
        self.settings = settings
        self.source = source
        self.api_key = ""
        if source == "serper":
            self.api_key = clean_env("SERPER_API_KEY") if api_key is None else api_key
            if not self.api_key:
                raise SearchError("SERPER_API_KEY is not set")
        if source == "feeds" and not self._all_feeds():
            raise SearchError("no feeds are listed in [search] feeds")
        self.rng = rng or random.Random()
        self._asked = set()
        self._last_arxiv_request = None

    # ------------------------------------------------------------------
    # What to ask
    # ------------------------------------------------------------------

    def _all_feeds(self):
        feeds = []
        for url in self.settings["feeds"]:
            url = url.strip()
            if url and url not in feeds:
                feeds.append(url)
        return feeds

    def _remaining(self):
        """Feeds or search phrases not asked yet in this run."""
        pool = self._all_feeds() if self.source == "feeds" else []
        if self.source != "feeds":
            for query in self.settings["queries"]:
                query = query.strip()
                if query and query not in pool:
                    pool.append(query)
        return [entry for entry in pool if entry not in self._asked]

    @property
    def exhausted(self):
        """True when there is nothing left to ask this source."""
        return not self._remaining()

    def pick_queries(self, use_angles=True):
        """Choose what to ask next: every feed, or a few random search phrases."""
        pool = self._remaining()

        if self.source == "feeds":
            # Reading feeds is free, so read them all. The random order decides
            # which site's newest story is considered first.
            self.rng.shuffle(pool)
            self._asked.update(pool)
            return pool

        count = min(self.settings["queries_per_run"], len(pool))
        chosen = self.rng.sample(pool, count)
        self._asked.update(chosen)

        # Angles suit Google's loose matching. arXiv looks for the exact
        # phrase, so a longer phrase would only find fewer papers.
        angles = [a.strip() for a in self.settings["angles"] if a.strip()]
        if use_angles and angles and self.source == "serper":
            chosen = [f"{query} {self.rng.choice(angles)}" for query in chosen]
        return chosen

    # ------------------------------------------------------------------
    # Asking each source
    # ------------------------------------------------------------------

    def _ask(self, query):
        """One request: (results, None) when it worked, (None, reason) when not."""
        try:
            return self.search(query), None
        except SearchError as e:
            return None, str(e)
        except Exception as e:
            if self.source != "feeds":
                raise
            # A site can publish anything at its feed address, and one odd
            # feed must not stop a run that reads a hundred others.
            return None, f"{site_name(query)} sent a feed that cannot be used ({type(e).__name__})"

    def _ask_all(self, queries):
        """Ask everything, in order. Feeds are read side by side; searches are
        sent one at a time (arXiv asks for a pause, Serper charges per search)."""
        if self.source == "feeds" and len(queries) > 1:
            with ThreadPoolExecutor(max_workers=FEED_WORKERS) as pool:
                return list(pool.map(self._ask, queries))
        return [self._ask(query) for query in queries]

    def search(self, query):
        """Ask the source once and return its results as topic dictionaries."""
        if self.source == "feeds":
            return self._read_feed(query)
        if self.source == "arxiv":
            return self._search_arxiv(query)
        return self._search_serper(query)

    def _oldest_allowed(self):
        max_age = FRESHNESS_DAYS.get(self.settings["freshness"])
        return datetime.now(timezone.utc) - timedelta(days=max_age) if max_age else None

    def _read_feed(self, url):
        """The newest stories of one RSS or Atom feed."""
        site = site_name(url)
        for attempt in (1, 2):
            try:
                response = requests.get(url, headers=FEED_HEADERS, timeout=FEED_TIMEOUT_SECONDS)
                break
            except requests.Timeout as e:
                raise SearchError(f"{site} took too long to answer") from e
            except requests.RequestException as e:
                # A dropped connection usually works on the second try.
                if attempt == 2:
                    raise SearchError(f"could not reach {site} ({type(e).__name__})") from e
        if response.status_code != 200:
            raise SearchError(f"{site} answered {response.status_code}")
        try:
            root = ET.fromstring(response.content.strip())
        except ET.ParseError as e:
            raise SearchError(f"{site} did not send a readable feed") from e

        stories = []
        if root.tag == ATOM + "feed":
            for entry in root.findall(ATOM + "entry"):
                links = entry.findall(ATOM + "link")
                link = next(
                    (l.get("href", "") for l in links if l.get("rel", "alternate") == "alternate"),
                    links[0].get("href", "") if links else "",
                )
                stories.append((
                    first_text(entry, ATOM + "published", ATOM + "updated"),
                    entry.findtext(ATOM + "title"),
                    link,
                    entry.findtext(ATOM + "summary"),
                    entry.findtext(ATOM + "content"),
                ))
        else:
            # RSS 2.0 tags have no namespace; RSS 1.0 puts the same tags in one.
            ns = "" if root.find(".//item") is not None else RSS1
            for item in root.iter(ns + "item"):
                link = first_text(item, ns + "link")
                if not link:
                    # The id of a story is often, but not always, its address.
                    guid = first_text(item, "guid").strip()
                    link = guid if guid.startswith(("http://", "https://")) else ""
                stories.append((
                    first_text(item, ns + "pubDate", DC_DATE),
                    item.findtext(ns + "title"),
                    link,
                    item.findtext(ns + "description"),
                    item.findtext(RSS_FULL_TEXT),
                ))

        oldest = self._oldest_allowed()
        topics = []
        for date_text, title, link, summary, full_text in stories:
            when = parse_date(date_text)
            if oldest and when and when < oldest:
                continue
            # Many feeds give a one-line summary or none; the full text, when
            # the feed carries it, gives the model real facts to work from.
            snippet = plain_text(summary)
            if len(snippet) < 200 and full_text:
                snippet = plain_text(full_text)
            topics.append((
                when,
                {
                    "title": plain_text(title),
                    "snippet": snippet[:SNIPPET_LIMIT],
                    "link": (link or "").strip(),
                    "source": site_name((link or "").strip()) or site,
                    "date": when.strftime("%Y-%m-%d") if when else "",
                    "query": url,
                },
            ))

        # Newest first; stories without a date keep their place at the end.
        very_old = datetime.min.replace(tzinfo=timezone.utc)
        topics.sort(key=lambda pair: pair[0] or very_old, reverse=True)
        return [topic for _, topic in topics[: self.settings["results_per_query"]]]

    def _search_arxiv(self, query):
        """The newest arXiv papers containing the phrase. The abstract becomes the snippet."""
        phrase = query.replace('"', " ").strip()
        search_query = f'all:"{phrase}"'
        categories = [c.strip() for c in self.settings["arxiv_categories"] if c.strip()]
        if categories:
            search_query = (
                "(" + " OR ".join(f"cat:{c}" for c in categories) + ") AND " + search_query
            )

        if self._last_arxiv_request is not None:
            wait = ARXIV_PAUSE_SECONDS - (time.monotonic() - self._last_arxiv_request)
            if wait > 0:
                time.sleep(wait)

        try:
            response = requests.get(
                ARXIV_URL,
                params={
                    "search_query": search_query,
                    "sortBy": "submittedDate",
                    "sortOrder": "descending",
                    "max_results": self.settings["results_per_query"],
                },
                timeout=30,
            )
        except requests.RequestException as e:
            raise SearchError(f"could not reach arXiv: {e}") from e
        finally:
            self._last_arxiv_request = time.monotonic()

        if response.status_code != 200:
            raise SearchError(f"arXiv answered {response.status_code}")

        try:
            feed = ET.fromstring(response.content)
        except ET.ParseError as e:
            raise SearchError(f"arXiv sent an unreadable answer: {e}") from e

        oldest = self._oldest_allowed()
        topics = []
        for entry in feed.findall(ATOM + "entry"):
            published = (entry.findtext(ATOM + "published") or "").strip()
            when = parse_date(published)
            if oldest and when and when < oldest:
                continue

            # http://arxiv.org/abs/2612.41435v1 -> https://arxiv.org/abs/2612.41435
            # so a revised version of a paper is not mistaken for a new one.
            link = (entry.findtext(ATOM + "id") or "").strip()
            link = re.sub(r"v\d+$", "", link).replace("http://", "https://", 1)

            topics.append(
                {
                    "title": " ".join((entry.findtext(ATOM + "title") or "").split()),
                    "snippet": " ".join((entry.findtext(ATOM + "summary") or "").split()),
                    "link": link,
                    "source": "arXiv",
                    "date": published[:10],
                    "query": query,
                }
            )
        return topics

    def _search_serper(self, query):
        """One Google search through Serper (costs one credit)."""
        url, results_key = SERPER_ENDPOINTS[self.settings["type"]]
        payload = {
            "q": query,
            "num": self.settings["results_per_query"],
            "gl": self.settings["country"],
            "hl": self.settings["language"],
        }
        freshness = SERPER_FRESHNESS.get(self.settings["freshness"])
        if freshness:
            payload["tbs"] = freshness

        try:
            response = requests.post(
                url,
                headers={"X-API-KEY": self.api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=15,
            )
        except requests.RequestException as e:
            raise SearchError(f"could not reach Serper: {e}") from e

        if response.status_code != 200:
            raise SearchError(
                f"Serper answered {response.status_code}: {error_message(response)}"
            )

        return [
            {
                "title": (item.get("title") or "").strip(),
                "snippet": (item.get("snippet") or "").strip(),
                "link": (item.get("link") or "").strip(),
                "source": item.get("source") or "",
                "date": item.get("date") or "",
                "query": query,
            }
            for item in response.json().get(results_key, [])
        ]

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------

    def _matches_domain(self, link, domains):
        host = site_name(link)
        for domain in domains:
            domain = domain.strip().lower()
            if not domain:
                continue
            if domain.endswith("."):
                # "blog." means any address with a "blog" part: blog.google,
                # engineering.blog.example.com, ...
                if host.startswith(domain) or "." + domain in host:
                    return True
            elif host == domain or host.endswith("." + domain):
                return True
        return False

    def is_trusted(self, link):
        # A feed is in the list because the user chose that site.
        if self.source == "feeds":
            return True
        return self._matches_domain(link, self.settings["trusted_domains"])

    def is_blocked(self, link):
        return self._matches_domain(link, self.settings["blocked_domains"])

    def _is_on_topic(self, topic):
        required = [k.strip().lower() for k in self.settings["required_keywords"] if k.strip()]
        if not required:
            return True
        text = f"{topic['title']} {topic['snippet']}".lower()
        return any(
            re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", text)
            for keyword in required
        )

    def find_topics(self, use_angles=True):
        """Ask the source and return usable topics, trusted sites first.

        Returns an empty list when there is nothing left to ask or nothing
        passed the filters. Raises SearchError only if every request failed,
        so one site being down does not stop the run.
        """
        queries = self.pick_queries(use_angles)
        batches, errors = [], []
        for query, (found, error) in zip(queries, self._ask_all(queries)):
            if error:
                errors.append(error)
            else:
                batches.append(found)

            # With a hundred feeds, one line per feed would bury the log, so
            # only the feeds that failed are named.
            if self.source == "feeds":
                if error:
                    print(f"      skipped: {error}")
            elif error:
                print(f"      '{query}': failed - {error}")
            else:
                print(f"      '{query}': {len(found)} result(s)")

        if self.source == "feeds" and queries:
            print(f"      {len(batches)} of {len(queries)} feeds answered, "
                  f"{sum(len(batch) for batch in batches)} recent stories")

        if errors and not batches:
            raise SearchError(errors[0])

        # Take the first result of every feed or phrase, then the second of
        # each, and so on, so no single one crowds out the others.
        results = [
            topic for row in zip_longest(*batches) for topic in row if topic is not None
        ]

        trusted, others, seen = [], [], set()
        for topic in results:
            topic["link"] = without_tracking(topic["link"])
            link_key = normalize_url(topic["link"])
            if not topic["title"] or not link_key or link_key in seen:
                continue
            seen.add(link_key)

            if self.is_blocked(topic["link"]):
                continue
            if len(topic["title"].split()) < self.settings["min_title_words"]:
                continue
            if not self._is_on_topic(topic):
                continue

            (trusted if self.is_trusted(topic["link"]) else others).append(topic)

        return trusted if self.settings["trusted_only"] else trusted + others

    def check(self):
        """Prove this source works. Returns a short description of what was found."""
        if self.source != "feeds":
            found = self.search("large language models")
            return f"test search returned {len(found)} result(s)"

        feeds = self._all_feeds()
        unreadable, first_error = [], ""
        for url, (_, error) in zip(feeds, self._ask_all(feeds)):
            if error:
                unreadable.append(site_name(url))
                first_error = first_error or error
        if len(unreadable) == len(feeds):
            raise SearchError(f"none of the {len(feeds)} feeds could be read ({first_error})")

        detail = f"{len(feeds) - len(unreadable)} of {len(feeds)} feeds readable"
        if unreadable:
            detail += f" (not answering now: {', '.join(unreadable)})"
        return detail
