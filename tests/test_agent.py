"""Tests for the agent. They never touch the network or send email.

Run from the project folder:  python -m unittest discover tests
"""

import json
import os
import random
import smtplib
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import main  # noqa: E402
from agent import delivery  # noqa: E402
from agent.config import DEFAULTS, ConfigError, load_config  # noqa: E402
from agent.memory import (  # noqa: E402
    Memory,
    MemoryFileError,
    load_style_examples,
    normalize_url,
)
from agent.search import SearchEngine, SearchError  # noqa: E402
from agent.writer import ContentWriter, WriterError  # noqa: E402


class FakeResponse:
    def __init__(self, status_code=200, data=None, text=""):
        self.status_code = status_code
        self._data = data
        self.text = text or json.dumps(data or {})

    def json(self):
        if self._data is None:
            raise ValueError("no json")
        return self._data


def chat_answer(text, finish_reason="stop"):
    return FakeResponse(
        200, {"choices": [{"message": {"content": text}, "finish_reason": finish_reason}]}
    )


def news_answer(*items):
    return FakeResponse(200, {"news": [dict(item) for item in items]})


def arxiv_answer(*papers):
    """An arXiv API answer. Each paper is (id, title, abstract, days_old)."""
    entries = []
    for arxiv_id, title, abstract, days_old in papers:
        published = (datetime.now(timezone.utc) - timedelta(days=days_old)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        entries.append(
            f"<entry><id>http://arxiv.org/abs/{arxiv_id}</id>"
            f"<published>{published}</published>"
            f"<title>{title}</title><summary>{abstract}</summary></entry>"
        )
    xml = '<feed xmlns="http://www.w3.org/2005/Atom">' + "".join(entries) + "</feed>"
    response = FakeResponse(200, None, xml)
    response.content = xml.encode("utf-8")
    return response


def feed_date(days_old):
    return datetime.now(timezone.utc) - timedelta(days=days_old)


def xml_response(xml):
    response = FakeResponse(200, None, xml)
    response.content = xml.encode("utf-8")
    return response


def rss_answer(*stories):
    """An RSS feed. Each story is a dict: title, link, days_old, description, full."""
    items = []
    for story in stories:
        parts = [f"<title>{story['title']}</title>"]
        if story.get("link"):
            parts.append(f"<link>{story['link']}</link>")
        if story.get("guid"):
            parts.append(f"<guid>{story['guid']}</guid>")
        if story.get("days_old") is not None:
            stamp = feed_date(story["days_old"]).strftime("%a, %d %b %Y %H:%M:%S +0000")
            parts.append(f"<pubDate>{stamp}</pubDate>")
        if "description" in story:
            parts.append(f"<description><![CDATA[{story['description']}]]></description>")
        if "full" in story:
            parts.append(f"<content:encoded><![CDATA[{story['full']}]]></content:encoded>")
        items.append("<item>" + "".join(parts) + "</item>")
    return xml_response(
        '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
        "<channel><title>Site</title>" + "".join(items) + "</channel></rss>"
    )


def story(title, link, days_old=1, description="A new AI model was released"):
    return {"title": title, "link": link, "days_old": days_old, "description": description}


def setUpModule():
    # Any request a test forgot to fake fails loudly instead of going online.
    guard = mock.patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError("a test tried to use the real network"),
    )
    guard.start()
    unittest.addModuleCleanup(guard.stop)


def article(title, link, snippet="A new AI model was released"):
    return {"title": title, "link": link, "snippet": snippet, "source": "Example"}


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def settings(section, **changes):
    values = json.loads(json.dumps(DEFAULTS[section]))
    values.update(changes)
    return values


class TempDirTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name

    def path(self, name):
        return os.path.join(self.dir, name)

    def write(self, name, text):
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(text)
        return self.path(name)


# ---------------------------------------------------------------------------
# config
# ---------------------------------------------------------------------------

class ConfigTests(TempDirTest):
    def test_missing_default_file_gives_defaults(self):
        self.assertEqual(load_config(self.path("nope.toml")), DEFAULTS)

    def test_missing_explicit_file_is_an_error(self):
        with self.assertRaises(ConfigError):
            load_config(self.path("nope.toml"), must_exist=True)

    def test_shipped_config_file_matches_the_defaults(self):
        # config.toml documents every option with its default; if the two
        # drift apart the README and the comments become wrong.
        self.assertEqual(load_config(os.path.join(ROOT, "config.toml")), DEFAULTS)

    def test_default_feeds_cover_more_than_100_different_sites(self):
        feeds = DEFAULTS["search"]["feeds"]
        self.assertEqual(len(feeds), len(set(feeds)), "a feed is listed twice")
        for url in feeds:
            self.assertRegex(url, r"^https://[^/\s]+\.[a-z]+/\S*$")
        sites = {urlsplit(url).netloc.removeprefix("www.") for url in feeds}
        self.assertGreater(len(sites), 100)

    def test_partial_file_overrides_only_what_it_names(self):
        path = self.write("c.toml", '[post]\nlanguage = "English"\nvariants = 3\n')
        config = load_config(path)
        self.assertEqual(config["post"]["language"], "English")
        self.assertEqual(config["post"]["variants"], 3)
        self.assertEqual(config["post"]["hashtags"], DEFAULTS["post"]["hashtags"])
        self.assertEqual(config["search"], DEFAULTS["search"])

    def test_misspelled_option_is_rejected_by_name(self):
        path = self.write("c.toml", '[post]\nlangauge = "English"\n')
        with self.assertRaisesRegex(ConfigError, "langauge"):
            load_config(path)

    def test_unknown_section_is_rejected(self):
        path = self.write("c.toml", "[posts]\nvariants = 2\n")
        with self.assertRaisesRegex(ConfigError, r"\[posts\]"):
            load_config(path)

    def test_wrong_type_is_rejected(self):
        for body in (
            '[post]\nemojis = "no"\n',
            "[post]\nhashtags = \"#AI\"\n",
            '[search]\nqueries_per_run = "3"\n',
            "[search]\nqueries_per_run = true\n",
        ):
            with self.subTest(body=body), self.assertRaises(ConfigError):
                load_config(self.write("c.toml", body))

    def test_out_of_range_and_bad_choice_are_rejected(self):
        for body in (
            "[post]\nvariants = 0\n",
            "[post]\nvariants = 9\n",
            "[memory]\nsimilarity_threshold = 1.5\n",
            '[search]\ntype = "images"\n',
            '[search]\nfreshness = "hour"\n',
            "[search]\nqueries = []\n",
            "[search]\nsources = []\n",
            '[search]\nsources = ["serper", "bing"]\n',
            '[search]\nfeeds = "https://a.example/feed"\n',
        ):
            with self.subTest(body=body), self.assertRaises(ConfigError):
                load_config(self.write("c.toml", body))

    def test_paragraphs_may_be_a_plain_number(self):
        config = load_config(self.write("c.toml", "[post]\nparagraphs = 3\n"))
        self.assertEqual(config["post"]["paragraphs"], "3")

    def test_whole_number_accepted_where_decimal_expected(self):
        config = load_config(self.write("c.toml", "[model]\ntemperature = 1\n"))
        self.assertEqual(config["model"]["temperature"], 1)

    def test_broken_toml_is_reported(self):
        with self.assertRaisesRegex(ConfigError, "not valid TOML"):
            load_config(self.write("c.toml", "[post\nlanguage = \n"))


# ---------------------------------------------------------------------------
# memory
# ---------------------------------------------------------------------------

class MemoryTests(TempDirTest):
    def memory_with(self, entries):
        path = self.write("memory.txt", json.dumps(entries, ensure_ascii=False))
        return Memory(path)

    def test_creates_an_empty_file_when_missing(self):
        memory = Memory(self.path("sub/memory.txt"))
        self.assertEqual(memory.load_all(), [])

    def test_same_link_is_a_duplicate_despite_tracking_parameters(self):
        memory = self.memory_with(
            [{"post_number": 1, "title": "Old", "url": "https://www.example.com/a/"}]
        )
        reason = memory.find_duplicate(
            "Completely different words here", "http://example.com/a?utm_source=x"
        )
        self.assertIn("same link", reason)

    def test_same_short_title_is_a_duplicate(self):
        # "News" was posted 21 times by the old check, which skipped any
        # title with fewer than two meaningful words.
        memory = self.memory_with([{"post_number": 59, "title": "News", "summary": "x"}])
        self.assertIn("same title", memory.find_duplicate("News", "https://a.example/news"))

    def test_title_cut_by_the_search_engine_still_matches(self):
        memory = self.memory_with([{"post_number": 4, "title": "More ways to build agents ..."}])
        self.assertTrue(memory.is_topic_used("More ways to build agents"))

    def test_similar_titles_are_duplicates_and_different_ones_are_not(self):
        memory = self.memory_with(
            [{"post_number": 3, "title": "OpenAI releases Agents toolkit for enterprise builders"}]
        )
        self.assertTrue(memory.is_topic_used("OpenAI Agents toolkit: enterprise builders rejoice"))
        self.assertFalse(memory.is_topic_used("Mistral ships small multilingual embedding model"))

    def test_threshold_is_configurable(self):
        entries = [{"post_number": 3, "title": "Anthropic agents evaluation harness explained"}]
        title = "Anthropic agents benchmark results published today"  # 2 of 6 words shared
        path = self.write("memory.txt", json.dumps(entries))
        self.assertFalse(Memory(path, similarity_threshold=0.7).is_topic_used(title))
        self.assertTrue(Memory(path, similarity_threshold=0.3).is_topic_used(title))

    def test_old_style_entries_are_examples_not_topics(self):
        memory = self.memory_with(
            [
                {"post_number": 1, "post_title": "My post", "post_summary": "  text one  "},
                {"post_number": 2, "post_title": "Other", "post_summary": "text two"},
                {"post_number": 3, "title": "A real generated topic", "summary": "s"},
            ]
        )
        self.assertEqual(len(memory.topics()), 1)
        self.assertEqual(memory.legacy_style_examples(), ["text one", "text two"])
        self.assertFalse(memory.is_topic_used("My post"))

    def test_add_entry_appends_and_numbers(self):
        memory = self.memory_with([{"post_number": 1, "title": "First topic here"}])
        entry = memory.add_entry("Second topic here", "summary", "https://example.com/b")
        self.assertEqual(entry["post_number"], 2)
        self.assertRegex(entry["date"], r"^\d{4}-\d{2}-\d{2}$")
        saved = json.loads(read_text(memory.filepath))
        self.assertEqual([e["title"] for e in saved], ["First topic here", "Second topic here"])
        self.assertEqual(saved[1]["url"], "https://example.com/b")
        self.assertFalse(os.path.exists(memory.filepath + ".tmp"))

    def test_arabic_is_stored_readable(self):
        memory = self.memory_with([])
        memory.add_entry("Topic title here", "ملخص عربي")
        self.assertIn("ملخص عربي", read_text(memory.filepath))

    def test_corrupt_file_stops_instead_of_wiping_history(self):
        path = self.write("memory.txt", '[{"title": "kept"}, ')
        memory = Memory(path)
        with self.assertRaises(MemoryFileError):
            memory.add_entry("New topic title", "s")
        self.assertEqual(read_text(path), '[{"title": "kept"}, ')

    def test_normalize_url(self):
        self.assertEqual(normalize_url("https://WWW.Example.com/A/b/"), "example.com/A/b")
        self.assertEqual(normalize_url("http://x.com/p?id=7&utm_medium=m"), "x.com/p?id=7")
        self.assertEqual(normalize_url(""), "")

    def test_style_examples_from_file(self):
        memory = self.memory_with([{"post_number": 1, "post_summary": "legacy"}])
        path = self.write("style.txt", "first post\nline two\n\n---\n\nsecond #AI\n----\nthird\n")
        self.assertEqual(
            load_style_examples(path, memory, 2), ["first post\nline two", "second #AI"]
        )
        self.assertEqual(len(load_style_examples(path, memory, 5)), 3)
        self.assertEqual(load_style_examples(path, memory, 0), [])

    def test_style_examples_fall_back_to_memory_file(self):
        memory = self.memory_with([{"post_number": 1, "post_summary": "legacy"}])
        self.assertEqual(load_style_examples(self.path("none.txt"), memory, 2), ["legacy"])
        self.assertEqual(load_style_examples(self.write("empty.txt", " \n"), memory, 2), ["legacy"])

    def test_repository_data_files_are_usable(self):
        memory = Memory(os.path.join(ROOT, "data", "used_topics.txt"))
        self.assertGreater(len(memory.topics()), 0)
        examples = load_style_examples(
            os.path.join(ROOT, "data", "style_examples.txt"), memory, 2
        )
        self.assertEqual(len(examples), 2)
        self.assertNotIn("hashtag#", "".join(examples))


# ---------------------------------------------------------------------------
# search
# ---------------------------------------------------------------------------

class SearchTests(unittest.TestCase):
    def engine(self, source="serper", **changes):
        return SearchEngine(
            settings("search", **changes), source, api_key="k", rng=random.Random(1)
        )

    # -- feeds ---------------------------------------------------------------

    def test_feeds_need_no_key_but_need_a_feed(self):
        with mock.patch.dict(os.environ, {"SERPER_API_KEY": ""}):
            SearchEngine(settings("search"), "feeds")
            with self.assertRaisesRegex(SearchError, "no feeds"):
                SearchEngine(settings("search", feeds=[" "]), "feeds")

    def test_rss_feed_is_read_newest_first_within_freshness(self):
        answer = rss_answer(
            story("Older but fresh AI story", "https://site.example/b", days_old=3),
            story("Too old AI story", "https://site.example/c", days_old=30),
            story("Newest &amp; best &lt;b&gt;AI&lt;/b&gt; story", "https://www.site.example/a", days_old=0,
                  description="<p>Tom &amp; Jerry <a href='x'>built</a>\n an   LLM.</p>"),
            {"title": "Undated AI story", "link": "https://site.example/d", "description": "x"},
        )
        with mock.patch("requests.get", return_value=answer) as get:
            found = self.engine("feeds").search("https://www.site.example/feed/")
        self.assertEqual(get.call_args.args[0], "https://www.site.example/feed/")
        self.assertIn("User-Agent", get.call_args.kwargs["headers"])
        self.assertEqual(
            [t["link"] for t in found],
            ["https://www.site.example/a", "https://site.example/b", "https://site.example/d"],
        )
        self.assertEqual(found[0]["title"], "Newest & best AI story")
        self.assertEqual(found[0]["snippet"], "Tom & Jerry built an LLM.")
        self.assertEqual(found[0]["source"], "site.example")
        self.assertRegex(found[0]["date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_feed_freshness_any_keeps_everything_and_limit_applies(self):
        stories = [story(f"AI story number {n}", f"https://s.example/{n}", days_old=n * 40)
                   for n in range(6)]
        with mock.patch("requests.get", return_value=rss_answer(*stories)):
            everything = self.engine("feeds", freshness="any").search("https://s.example/feed")
            limited = self.engine("feeds", freshness="any", results_per_query=2).search(
                "https://s.example/feed")
        self.assertEqual(len(everything), 6)
        self.assertEqual([t["link"] for t in limited], ["https://s.example/0", "https://s.example/1"])

    def test_feed_uses_full_text_when_the_summary_is_short(self):
        long_text = "<p>" + "Real details about the model. " * 100 + "</p>"
        answer = rss_answer(
            {"title": "Short summary story", "link": "https://s.example/1", "days_old": 0,
             "description": "Tiny", "full": long_text},
            {"title": "Good summary story", "link": "https://s.example/2", "days_old": 1,
             "description": "S" * 300, "full": long_text},
            {"title": "No link story", "guid": "https://s.example/3", "days_old": 2},
        )
        with mock.patch("requests.get", return_value=answer):
            found = self.engine("feeds").search("https://s.example/feed")
        self.assertTrue(found[0]["snippet"].startswith("Real details about the model."))
        self.assertEqual(len(found[0]["snippet"]), 1500)
        self.assertEqual(found[1]["snippet"], "S" * 300)
        self.assertEqual(found[2]["link"], "https://s.example/3")
        self.assertEqual(found[2]["snippet"], "")

    def test_atom_feed(self):
        stamp = feed_date(1).strftime("%Y-%m-%dT%H:%M:%SZ")
        answer = xml_response(
            '<feed xmlns="http://www.w3.org/2005/Atom"><title>Blog</title>'
            f"<entry><title>Atom AI story</title><updated>{stamp}</updated>"
            '<link rel="self" href="https://b.example/self"/>'
            '<link rel="alternate" href="https://b.example/post"/>'
            "<summary>Short</summary><content>&lt;p&gt;" + "Long body. " * 30 + "&lt;/p&gt;</content>"
            "</entry>"
            f"<entry><title>Second story</title><published>{stamp}</published>"
            '<link href="https://b.example/two"/><summary>S</summary></entry></feed>'
        )
        with mock.patch("requests.get", return_value=answer):
            found = self.engine("feeds").search("https://b.example/atom.xml")
        self.assertEqual([t["link"] for t in found], ["https://b.example/post", "https://b.example/two"])
        self.assertTrue(found[0]["snippet"].startswith("Long body. Long body."))

    def test_feed_errors(self):
        import requests as real_requests
        cases = (
            (dict(return_value=FakeResponse(429, None, "slow down")), "s.example answered 429"),
            (dict(return_value=xml_response("<html>not a feed")), "did not send a readable feed"),
            (dict(side_effect=real_requests.ConnectionError("no route")), "could not reach s.example"),
        )
        for how, expected in cases:
            with self.subTest(expected=expected), mock.patch("requests.get", **how):
                with self.assertRaisesRegex(SearchError, expected):
                    self.engine("feeds").search("https://s.example/feed")

    def test_dropped_connection_is_tried_again_but_a_slow_site_is_not(self):
        import requests as real_requests
        good = rss_answer(story("An AI story today", "https://s.example/1"))
        dropped = real_requests.ConnectionError("connection reset")
        with mock.patch("requests.get", side_effect=[dropped, good]) as get:
            found = self.engine("feeds").search("https://s.example/feed")
        self.assertEqual(len(found), 1)
        self.assertEqual(get.call_count, 2)

        with mock.patch("requests.get", side_effect=dropped) as get:
            with self.assertRaisesRegex(SearchError, r"could not reach s.example \(ConnectionError\)"):
                self.engine("feeds").search("https://s.example/feed")
        self.assertEqual(get.call_count, 2)

        with mock.patch("requests.get", side_effect=real_requests.ReadTimeout("slow")) as get:
            with self.assertRaisesRegex(SearchError, "s.example took too long to answer"):
                self.engine("feeds").search("https://s.example/feed")
        self.assertEqual(get.call_count, 1)

    def test_rss_1_feed_with_dc_date(self):
        stamp = feed_date(1).strftime("%Y-%m-%dT%H:%M:%SZ")
        answer = xml_response(
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
            'xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/">'
            "<channel><title>Journal</title></channel>"
            "<item><title>A journal paper about LLMs</title><link>https://j.example/1</link>"
            f"<description>Abstract text</description><dc:date>{stamp}</dc:date></item>"
            "<item><title>An old journal paper</title><link>https://j.example/2</link>"
            "<dc:date>2020-01-01T00:00:00Z</dc:date></item></rdf:RDF>"
        )
        with mock.patch("requests.get", return_value=answer):
            found = self.engine("feeds").search("https://j.example/rss")
        self.assertEqual([t["link"] for t in found], ["https://j.example/1"])
        self.assertEqual(found[0]["title"], "A journal paper about LLMs")
        self.assertEqual(found[0]["snippet"], "Abstract text")
        self.assertRegex(found[0]["date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_story_id_becomes_the_link_only_when_it_is_an_address(self):
        answer = rss_answer(
            {"title": "AI story whose id is its address", "guid": "https://s.example/1", "days_old": 0},
            {"title": "AI story whose id is a code", "guid": "post-4821", "days_old": 1},
        )
        with mock.patch("requests.get", return_value=answer), mock.patch("builtins.print"):
            found = self.engine("feeds").search("https://s.example/feed")
            usable = self.engine("feeds", feeds=["https://s.example/feed"]).find_topics()
        self.assertEqual([t["link"] for t in found], ["https://s.example/1", ""])
        self.assertEqual([t["link"] for t in usable], ["https://s.example/1"])

    def test_placeholder_date_counts_as_no_date(self):
        answer = xml_response(
            '<feed xmlns="http://www.w3.org/2005/Atom">'
            "<entry><title>Story dated year one</title><updated>0001-01-01T00:00:00Z</updated>"
            '<link href="https://b.example/1"/></entry></feed>'
        )
        with mock.patch("requests.get", return_value=answer):
            found = self.engine("feeds").search("https://b.example/atom.xml")
        self.assertEqual([(t["link"], t["date"]) for t in found], [("https://b.example/1", "")])

    def test_feeds_are_read_at_the_same_time(self):
        # Each read waits for another one to be in progress, so reading one
        # feed after the other would time out here.
        together = threading.Barrier(2, timeout=10)

        def answer(url, **kwargs):
            together.wait()
            site = url.split("/")[2]
            return rss_answer(story(f"AI story from {site}", f"https://{site}/1"))

        feeds = ["https://a.example/f", "https://b.example/f"]
        with mock.patch("requests.get", side_effect=answer), mock.patch("builtins.print"):
            topics = self.engine("feeds", feeds=feeds).find_topics()
        self.assertEqual(len(topics), 2)

    def test_many_feeds_give_a_short_report_and_an_odd_feed_is_skipped(self):
        def answer(url, **kwargs):
            if "odd" in url:
                raise RuntimeError("something no feed should do")
            site = url.split("/")[2]
            return rss_answer(story(f"AI story from {site}", f"https://{site}/1", days_old=0))

        feeds = [f"https://site{n}.example/f" for n in range(40)] + ["https://odd.example/f"]
        with mock.patch("requests.get", side_effect=answer), mock.patch("builtins.print") as shown:
            topics = self.engine("feeds", feeds=feeds).find_topics()
        self.assertEqual(len(topics), 40)
        lines = [call.args[0].strip() for call in shown.call_args_list]
        self.assertEqual(sorted(lines), [
            "40 of 41 feeds answered, 40 recent stories",
            "skipped: odd.example sent a feed that cannot be used (RuntimeError)",
        ])

    def test_every_feed_is_read_once_per_run(self):
        engine = self.engine("feeds", feeds=["https://a.example/f", "https://b.example/f", "https://a.example/f"])
        self.assertFalse(engine.exhausted)
        self.assertEqual(sorted(engine.pick_queries()), ["https://a.example/f", "https://b.example/f"])
        self.assertTrue(engine.exhausted)
        self.assertEqual(engine.pick_queries(), [])

    def test_feeds_take_turns_and_a_dead_feed_is_skipped(self):
        def answer(url, **kwargs):
            if "dead" in url:
                return FakeResponse(503, None, "down")
            site = site_from(url)
            return rss_answer(
                story(f"First AI story from {site}", f"https://{site}/1", days_old=0),
                story(f"Second AI story from {site}", f"https://{site}/2", days_old=1),
                story("Gardening tips for spring", f"https://{site}/3", days_old=0,
                      description="Tulips and roses"),
            )

        def site_from(url):
            return url.split("/")[2]

        feeds = ["https://a.example/f", "https://dead.example/f", "https://b.example/f"]
        with mock.patch("requests.get", side_effect=answer), mock.patch("builtins.print"):
            # trusted_only shows that every listed feed counts as trusted.
            topics = self.engine("feeds", feeds=feeds, trusted_only=True).find_topics()
        links = [t["link"] for t in topics]
        self.assertEqual(len(links), 4)  # the off-topic gardening stories are filtered out
        self.assertEqual(set(links[:2]), {"https://a.example/1", "https://b.example/1"})
        self.assertEqual(set(links[2:]), {"https://a.example/2", "https://b.example/2"})

    def test_tracking_parameters_are_removed_from_links(self):
        answer = rss_answer(
            story("An AI story with a tracked link",
                  "https://s.example/a?utm_source=feed&amp;id=7&amp;utm_term=AI%2C+ML"),
            story("An AI story with a clean link", "https://s.example/b?page=2"),
        )
        with mock.patch("requests.get", return_value=answer), mock.patch("builtins.print"):
            topics = self.engine("feeds", feeds=["https://s.example/f"]).find_topics()
        self.assertEqual(
            [t["link"] for t in topics], ["https://s.example/a?id=7", "https://s.example/b?page=2"]
        )

    def test_all_feeds_dead_raises(self):
        with mock.patch("requests.get", return_value=FakeResponse(500, None, "x")), \
                mock.patch("builtins.print"):
            with self.assertRaisesRegex(SearchError, "answered 500"):
                self.engine("feeds", feeds=["https://a.example/f", "https://b.example/f"]).find_topics()

    def test_feed_check_reports_partial_and_total_failure(self):
        def answer(url, **kwargs):
            if "dead" in url:
                return FakeResponse(503, None, "down")
            return rss_answer(story("An AI story today", "https://a.example/1"))

        feeds = ["https://a.example/f", "https://dead.example/f"]
        with mock.patch("requests.get", side_effect=answer):
            self.assertEqual(
                self.engine("feeds", feeds=feeds).check(),
                "1 of 2 feeds readable (not answering now: dead.example)",
            )
            with self.assertRaisesRegex(SearchError, "none of the 1 feeds"):
                self.engine("feeds", feeds=["https://dead.example/f"]).check()

    # -- arxiv ---------------------------------------------------------------

    def test_arxiv_needs_no_key(self):
        with mock.patch.dict(os.environ, {"SERPER_API_KEY": ""}):
            SearchEngine(settings("search"), "arxiv")

    def test_arxiv_request_and_parsing(self):
        answer = arxiv_answer(
            ("2612.41435v2", "Looped  Weight-Space\n Programming", "We study\n  LLM agents.", 1),
        )
        with mock.patch("requests.get", return_value=answer) as get:
            found = self.engine("arxiv", results_per_query=4).search('fine "tuning" LLMs')
        self.assertEqual(get.call_args.args[0], "https://export.arxiv.org/api/query")
        self.assertEqual(
            get.call_args.kwargs["params"],
            {
                "search_query": '(cat:cs.CL OR cat:cs.AI OR cat:cs.LG) AND all:"fine  tuning  LLMs"',
                "sortBy": "submittedDate",
                "sortOrder": "descending",
                "max_results": 4,
            },
        )
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["title"], "Looped Weight-Space Programming")
        self.assertEqual(found[0]["snippet"], "We study LLM agents.")
        # No version suffix, so a revised paper is recognised as the same one.
        self.assertEqual(found[0]["link"], "https://arxiv.org/abs/2612.41435")
        self.assertEqual(found[0]["source"], "arXiv")

    def test_arxiv_without_categories(self):
        with mock.patch("requests.get", return_value=arxiv_answer()) as get:
            self.engine("arxiv", arxiv_categories=[]).search("AI agents")
        self.assertEqual(get.call_args.kwargs["params"]["search_query"], 'all:"AI agents"')

    def test_arxiv_freshness_drops_old_papers(self):
        answer = arxiv_answer(
            ("2612.00001v1", "Fresh paper about LLM agents", "abstract", 2),
            ("2611.00002v1", "Older paper about LLM agents", "abstract", 20),
        )
        with mock.patch("requests.get", return_value=answer):
            week = self.engine("arxiv", freshness="week").search("q")
            month = self.engine("arxiv", freshness="month").search("q")
            anytime = self.engine("arxiv", freshness="any").search("q")
        self.assertEqual([t["link"] for t in week], ["https://arxiv.org/abs/2612.00001"])
        self.assertEqual(len(month), 2)
        self.assertEqual(len(anytime), 2)

    def test_arxiv_errors(self):
        broken = FakeResponse(200, None, "<feed")
        broken.content = b"<feed"
        for answer, expected in ((FakeResponse(503, None, "busy"), "503"), (broken, "unreadable")):
            with self.subTest(expected=expected), mock.patch("requests.get", return_value=answer):
                with self.assertRaisesRegex(SearchError, expected):
                    self.engine("arxiv").search("q")

    def test_arxiv_waits_between_requests_and_adds_no_angles(self):
        engine = self.engine("arxiv", queries=["a", "b", "c"], queries_per_run=3)
        with mock.patch("requests.get", return_value=arxiv_answer()) as get, \
                mock.patch("time.sleep") as sleep, mock.patch("builtins.print"):
            engine.find_topics()
        self.assertEqual(get.call_count, 3)
        self.assertEqual(sleep.call_count, 2)  # not before the first request
        for call in sleep.call_args_list:
            self.assertGreater(call.args[0], 2)
        asked = sorted(c.kwargs["params"]["search_query"].split('all:"')[1].rstrip('"')
                       for c in get.call_args_list)
        self.assertEqual(asked, ["a", "b", "c"])

    def test_missing_key_is_reported(self):
        with mock.patch.dict(os.environ, {"SERPER_API_KEY": ""}):
            with self.assertRaisesRegex(SearchError, "SERPER_API_KEY"):
                SearchEngine(settings("search"), "serper")

    def test_key_from_environment_is_unquoted(self):
        with mock.patch.dict(os.environ, {"SERPER_API_KEY": ' "abc" '}):
            self.assertEqual(SearchEngine(settings("search"), "serper").api_key, "abc")

    def test_news_search_request(self):
        with mock.patch("requests.post", return_value=news_answer()) as post:
            self.engine(freshness="day", results_per_query=5).search("llm news")
        url = post.call_args.args[0]
        payload = post.call_args.kwargs["json"]
        self.assertEqual(url, "https://google.serper.dev/news")
        self.assertEqual(payload, {"q": "llm news", "num": 5, "gl": "us", "hl": "en", "tbs": "qdr:d"})
        self.assertEqual(post.call_args.kwargs["headers"]["X-API-KEY"], "k")

    def test_web_search_reads_organic_results_and_any_freshness_sends_no_filter(self):
        answer = FakeResponse(200, {"organic": [article("Title of the page", "https://a.com/1")]})
        with mock.patch("requests.post", return_value=answer) as post:
            found = self.engine(type="web", freshness="any").search("q")
        self.assertEqual(post.call_args.args[0], "https://google.serper.dev/search")
        self.assertNotIn("tbs", post.call_args.kwargs["json"])
        self.assertEqual(found[0]["link"], "https://a.com/1")

    def test_api_error_carries_the_servers_message(self):
        answer = FakeResponse(400, {"message": "Not enough credits", "statusCode": 400})
        with mock.patch("requests.post", return_value=answer):
            with self.assertRaisesRegex(SearchError, "400: Not enough credits"):
                self.engine().search("q")

    def test_queries_per_run_and_angles(self):
        engine = self.engine(queries_per_run=3)
        queries = engine.pick_queries()
        self.assertEqual(len(queries), 3)
        for query in queries:
            self.assertTrue(any(query.endswith(" " + a) for a in DEFAULTS["search"]["angles"]))
        plain = self.engine(angles=[]).pick_queries()
        self.assertTrue(set(plain) <= set(DEFAULTS["search"]["queries"]))

    def test_second_round_uses_other_phrases_without_angles(self):
        engine = self.engine(queries=["a", "b", "c", "d"], queries_per_run=3)
        first = {q.split(" ")[0] for q in engine.pick_queries()}
        second = engine.pick_queries(use_angles=False)
        self.assertEqual(len(second), 1)
        self.assertNotIn(second[0], first)
        self.assertEqual(engine.pick_queries(), [])

    def test_filters_and_trusted_sources_first(self):
        answer = news_answer(
            article("A startup shipped an AI model today", "https://random-site.io/x"),
            article("News", "https://openai.com/news"),                           # too short
            article("Crypto tokens fall again today", "https://coin.example/t", snippet="Prices"),
            article("Blocked site covers AI agents", "https://spam.example/a"),
            article("OpenAI ships new agents SDK", "https://openai.com/blog/sdk"),
            article("Same story duplicate link", "https://www.openai.com/blog/sdk/"),
            article("Google explains embedding models", "https://blog.google/embeddings"),
            article("", "https://openai.com/untitled"),
        )
        with mock.patch("requests.post", return_value=answer), mock.patch("builtins.print"):
            topics = self.engine(queries_per_run=1, blocked_domains=["spam.example"]).find_topics()
        self.assertEqual(
            [t["link"] for t in topics],
            [
                "https://openai.com/blog/sdk",
                "https://blog.google/embeddings",
                "https://random-site.io/x",
            ],
        )

    def test_trusted_only(self):
        answer = news_answer(
            article("A startup shipped an AI model today", "https://random-site.io/x"),
            article("OpenAI ships new agents SDK", "https://openai.com/blog/sdk"),
        )
        with mock.patch("requests.post", return_value=answer), mock.patch("builtins.print"):
            topics = self.engine(queries_per_run=1, trusted_only=True).find_topics()
        self.assertEqual([t["link"] for t in topics], ["https://openai.com/blog/sdk"])

    def test_keyword_filter_matches_whole_words_only(self):
        answer = news_answer(
            article("Retail email campaign maintains gains", "https://a.example/1", snippet="Sales"),
            article("Fine-tuning guide for small teams", "https://a.example/2", snippet="Tips"),
            article("How A.I. is changing the newsroom", "https://a.example/3", snippet="Report"),
            article("Geminid meteor shower peaks tonight", "https://a.example/4", snippet="Sky"),
        )
        with mock.patch("requests.post", return_value=answer), mock.patch("builtins.print"):
            topics = self.engine(queries_per_run=1).find_topics()
        self.assertEqual([t["link"] for t in topics], ["https://a.example/2", "https://a.example/3"])

    def test_domain_matching(self):
        engine = self.engine()
        self.assertTrue(engine.is_trusted("https://cloud.google.com/blog/x"))
        self.assertTrue(engine.is_trusted("https://www.arxiv.org/abs/1"))
        self.assertTrue(engine.is_trusted("https://research.example.org/paper"))
        self.assertFalse(engine.is_trusted("https://notgoogle.com/x"))
        self.assertFalse(engine.is_trusted("https://example.com/blog.html"))

    def test_one_failed_search_does_not_stop_the_run(self):
        answers = [
            FakeResponse(500, None, "server error"),
            news_answer(article("OpenAI ships new agents SDK", "https://openai.com/blog/sdk")),
        ]
        with mock.patch("requests.post", side_effect=answers), mock.patch("builtins.print"):
            topics = self.engine(queries_per_run=2).find_topics()
        self.assertEqual(len(topics), 1)

    def test_all_searches_failing_raises(self):
        answer = FakeResponse(403, {"message": "Unauthorized."})
        with mock.patch("requests.post", return_value=answer), mock.patch("builtins.print"):
            with self.assertRaisesRegex(SearchError, "403: Unauthorized"):
                self.engine().find_topics()


# ---------------------------------------------------------------------------
# writer
# ---------------------------------------------------------------------------

TOPIC = {
    "title": "OpenAI ships new agents SDK",
    "snippet": "The SDK adds tracing and guardrails",
    "link": "https://openai.com/blog/sdk",
    "source": "OpenAI",
}


class WriterTests(TempDirTest):
    def writer(self, model=None, **post_changes):
        return ContentWriter(
            settings("post", **post_changes), settings("model", **(model or {})), api_key="k"
        )

    def test_missing_key_is_reported(self):
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
            with self.assertRaisesRegex(WriterError, "OPENROUTER_API_KEY"):
                ContentWriter(settings("post"), settings("model"))

    def test_default_prompt(self):
        prompt = self.writer().build_prompt(TOPIC, ["my first post", "my second post"])
        for expected in (
            "Write only in Egyptian Arabic",
            "Mix technical English terms naturally",
            "No punctuation marks at all",
            "No emojis",
            "Hook rules",
            "Write 4-5 short paragraphs",
            "Make it feel like an engineer talking to engineers",
            "Example 1\nmy first post",
            "Example 2\nmy second post",
            "OpenAI ships new agents SDK\nThe SDK adds tracing and guardrails",
        ):
            self.assertIn(expected, prompt)
        # The link is added by code, so the model never needs to retype it.
        self.assertNotIn("https://openai.com/blog/sdk", prompt)

    def test_options_change_the_prompt(self):
        prompt = self.writer(
            language="English",
            mix_english_terms=False,
            punctuation=True,
            emojis=True,
            hook=False,
            paragraphs="3",
            tone="Friendly and simple",
            extra_instructions="End with one takeaway",
        ).build_prompt(TOPIC, [])
        self.assertIn("Write only in English", prompt)
        self.assertIn("Use normal punctuation", prompt)
        self.assertIn("Friendly and simple", prompt)
        self.assertIn("Write 3 short paragraphs", prompt)
        self.assertIn("Extra instructions\nEnd with one takeaway", prompt)
        for absent in (
            "No punctuation", "No emojis", "Hook rules", "Mix technical English",
            "Writing style examples", "users thinking style", "engineer talking",
        ):
            self.assertNotIn(absent, prompt)

    def test_custom_prompt_file(self):
        path = self.write(
            "prompt.txt",
            "Lang={language}\nT={topic_title}\nS={topic_snippet}\nL={source_link}\n"
            "{style_examples}\nKeep {this} and JSON {\"a\": 1}",
        )
        prompt = self.writer(prompt_file=path).build_prompt(TOPIC, ["mine"])
        self.assertEqual(
            prompt,
            "Lang=Egyptian Arabic\nT=OpenAI ships new agents SDK\n"
            "S=The SDK adds tracing and guardrails\nL=https://openai.com/blog/sdk\n"
            "Example 1\nmine\nKeep {this} and JSON {\"a\": 1}",
        )

    def test_missing_custom_prompt_file_is_a_settings_error(self):
        with self.assertRaises(ConfigError):
            self.writer(prompt_file=self.path("gone.txt")).build_prompt(TOPIC, [])

    def test_clean_post_removes_punctuation_but_keeps_names_intact(self):
        raw = (
            "الموديل الجديد GPT-4.5 سريع، وكمان (Node.js) شغال!\n\n"
            "التكلفة: قلت 30% في الـ inference؟ أيوه.\n"
        )
        self.assertEqual(
            self.writer().clean_post(raw),
            "الموديل الجديد GPT-4.5 سريع وكمان Node.js شغال\n\n"
            "التكلفة قلت 30% في الـ inference أيوه",
        )

    def test_clean_post_keeps_punctuation_when_allowed(self):
        raw = "First line, with commas. (Really!)"
        self.assertEqual(self.writer(punctuation=True).clean_post(raw), raw)

    def test_clean_post_removes_emojis_unless_allowed(self):
        raw = "خبر مهم 🔥 جدا ✅"
        self.assertEqual(self.writer().clean_post(raw), "خبر مهم جدا")
        self.assertEqual(self.writer(emojis=True).clean_post(raw), raw)

    def test_clean_post_drops_code_fence_and_trailing_link_and_hashtags(self):
        raw = "```\nالفقرة الاولى\n\nالفقرة التانية\n\nhttps://openai.com/blog/sdk\n\n#AI #NLP\n```"
        self.assertEqual(self.writer().clean_post(raw), "الفقرة الاولى\n\nالفقرة التانية")

    def test_assemble(self):
        self.assertEqual(
            self.writer(hashtags=["#AI", "RAG", " "]).assemble("body", "https://x.com/a"),
            "body\n\nhttps://x.com/a\n\n#AI #RAG",
        )
        self.assertEqual(
            self.writer(include_source_link=False, hashtags=[]).assemble("body", "https://x.com/a"),
            "body",
        )

    def test_generate_post_end_to_end(self):
        with mock.patch("requests.post", return_value=chat_answer("السطر الاول.\n\n#AI")) as post:
            result = self.writer().generate_post(TOPIC, [])
        self.assertEqual(
            result,
            "السطر الاول\n\nhttps://openai.com/blog/sdk\n\n#AI #NLP #LLMs #MachineLearning",
        )
        sent = post.call_args.kwargs["json"]
        self.assertEqual(sent["model"], "google/gemini-3-flash-preview")
        self.assertEqual(sent["max_tokens"], 1000)
        self.assertEqual(sent["temperature"], 0.7)

    def test_fallback_model_is_used_when_the_main_one_fails(self):
        answers = [
            FakeResponse(404, {"error": {"message": "No endpoints found", "code": 404}}),
            chat_answer("نص البوست"),
        ]
        with mock.patch("requests.post", side_effect=answers) as post, \
                mock.patch("builtins.print") as printed:
            text = self.writer(model={"name": "gone/model", "fallbacks": ["ok/model"]})._chat("p", 0.7, 100)
        self.assertEqual(text, "نص البوست")
        self.assertEqual(
            [call.kwargs["json"]["model"] for call in post.call_args_list],
            ["gone/model", "ok/model"],
        )
        self.assertIn("No endpoints found", " ".join(str(c) for c in printed.call_args_list))

    def test_empty_answer_and_error_inside_200_also_trigger_fallback(self):
        answers = [
            chat_answer("   ", finish_reason="length"),
            FakeResponse(200, {"error": {"message": "Provider returned error"}}),
            chat_answer("تمام"),
        ]
        with mock.patch("requests.post", side_effect=answers), mock.patch("builtins.print"):
            text = self.writer(model={"name": "a", "fallbacks": ["b", "c"]})._chat("p", 0.7, 100)
        self.assertEqual(text, "تمام")

    def test_all_models_failing_lists_every_reason(self):
        answer = FakeResponse(402, {"error": {"message": "Insufficient credits"}})
        with mock.patch("requests.post", return_value=answer):
            with self.assertRaises(WriterError) as caught:
                self.writer().generate_post(TOPIC, [])
        message = str(caught.exception)
        self.assertIn("google/gemini-3-flash-preview: HTTP 402: Insufficient credits", message)
        self.assertIn("google/gemini-3.1-flash-lite: HTTP 402", message)

    def test_summary_falls_back_to_the_title(self):
        with mock.patch("requests.post", return_value=chat_answer("  ملخص\nقصير ")):
            self.assertEqual(self.writer().generate_summary("post", "Title"), "ملخص قصير")
        with mock.patch("requests.post", return_value=FakeResponse(500, None, "down")), \
                mock.patch("builtins.print"):
            self.assertEqual(self.writer().generate_summary("post", "Title"), "Title")

    def test_check_accepts_an_empty_answer(self):
        with mock.patch("requests.post", return_value=chat_answer("")):
            self.assertEqual(self.writer().check(), "google/gemini-3-flash-preview")


# ---------------------------------------------------------------------------
# delivery
# ---------------------------------------------------------------------------

class DeliveryTests(TempDirTest):
    ENV = {"SENDER_EMAIL": "me@example.com", "SENDER_PASSWORD": "pw",
           "RECEIVER_EMAIL": "a@example.com; b@example.com ,"}

    def test_send_email(self):
        with mock.patch.dict(os.environ, self.ENV), mock.patch("smtplib.SMTP") as smtp:
            delivery.send_email(settings("email"), "Subject ع", "جسم الرسالة")
        smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=30)
        server = smtp.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("me@example.com", "pw")
        message = server.send_message.call_args.args[0]
        self.assertEqual(message["To"], "a@example.com, b@example.com")
        self.assertEqual(message.get_payload(decode=True).decode("utf-8"), "جسم الرسالة")
        server.quit.assert_called_once()

    def test_port_465_uses_ssl(self):
        with mock.patch.dict(os.environ, self.ENV), mock.patch("smtplib.SMTP_SSL") as smtp_ssl:
            delivery.send_email(settings("email", smtp_port=465), "s", "b")
        smtp_ssl.assert_called_once_with("smtp.gmail.com", 465, timeout=30)
        smtp_ssl.return_value.starttls.assert_not_called()

    def test_missing_credentials(self):
        env = dict(self.ENV, SENDER_PASSWORD="")
        with mock.patch.dict(os.environ, env), mock.patch("smtplib.SMTP") as smtp:
            with self.assertRaisesRegex(delivery.DeliveryError, "must all be set"):
                delivery.send_email(settings("email"), "s", "b")
        smtp.assert_not_called()

    def test_rejected_login_explains_app_passwords(self):
        with mock.patch.dict(os.environ, self.ENV), mock.patch("smtplib.SMTP") as smtp:
            smtp.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b"bad")
            with self.assertRaisesRegex(delivery.DeliveryError, "App Password"):
                delivery.send_email(settings("email"), "s", "b")

    def test_email_body(self):
        one = delivery.build_email_body(["POST"], TOPIC, "SUMMARY")
        self.assertIn("POST", one)
        self.assertIn("SUMMARY", one)
        self.assertIn(TOPIC["link"], one)
        self.assertNotIn("الاختيار", one)
        two = delivery.build_email_body(["FIRST", "SECOND"], TOPIC, "SUMMARY")
        self.assertIn("الاختيار 1 من 2", two)
        self.assertIn("الاختيار 2 من 2", two)
        self.assertLess(two.index("FIRST"), two.index("SECOND"))

    def test_save_post_never_overwrites(self):
        output = settings("output", posts_dir=self.path("posts"))
        first = delivery.save_post(output, ["one"], TOPIC)
        second = delivery.save_post(output, ["two", "three"], TOPIC)
        self.assertNotEqual(first, second)
        self.assertIn("one", read_text(first))
        text = read_text(second)
        self.assertIn("## Option 2", text)
        self.assertIn(TOPIC["link"], text)

    def test_run_summary_only_on_github(self):
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}):
            delivery.write_run_summary(["post"], TOPIC)  # must not fail
        path = self.path("summary.md")
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": path}):
            delivery.write_run_summary(["post text"], TOPIC)
        self.assertIn("post text", read_text(path))


# ---------------------------------------------------------------------------
# main (the whole run, with the network and mail server faked)
# ---------------------------------------------------------------------------

class MainTests(TempDirTest):
    ENV = {
        "SERPER_API_KEY": "s", "OPENROUTER_API_KEY": "o",
        "SENDER_EMAIL": "me@example.com", "SENDER_PASSWORD": "pw",
        "RECEIVER_EMAIL": "me@example.com",
        "AGENT_MODE": "", "AGENT_TOPIC": "", "AGENT_TOPIC_URL": "", "GITHUB_STEP_SUMMARY": "",
    }

    def setUp(self):
        super().setUp()
        self.memory_path = self.path("memory.txt").replace("\\", "/")
        with open(self.memory_path, "w", encoding="utf-8") as f:
            json.dump(
                [
                    {"post_number": 1, "post_title": "t", "post_summary": "مثال من كتابتي"},
                    {"post_number": 2, "title": "OpenAI ships new agents SDK",
                     "url": "https://openai.com/blog/sdk", "summary": "old"},
                ],
                f,
            )
        self.posts_dir = self.path("posts").replace("\\", "/")
        self.config_path = self.write_config()
        self.searches = []
        self.arxiv_searches = []
        self.prompts = []
        self.serper_credits = True
        self.feeds_up = True
        self.feed_reads = []

    def write_config(self, extra="", sources='["serper"]'):
        return self.write(
            "config.toml",
            f'[search]\nsources = {sources}\n'
            'feeds = ["https://news.example/feed", "https://lab.example/rss"]\n'
            f'[memory]\nfile = "{self.memory_path}"\nstyle_file = ""\n'
            f'[output]\nposts_dir = "{self.posts_dir}"\n' + extra,
        )

    def fake_get(self, url, **kwargs):
        if url.endswith(("/feed", "/rss")):
            self.feed_reads.append(url)
            if not self.feeds_up:
                return FakeResponse(503, None, "down")
            site = url.split("/")[2]
            return rss_answer(
                story("OpenAI ships new agents SDK", "https://openai.com/blog/sdk", days_old=0),
                story(f"Fresh LLM release covered by {site}", f"https://{site}/story", days_old=1,
                      description="The release adds a 1M token context window."),
            )
        if "arxiv" in url:
            self.arxiv_searches.append(kwargs["params"]["search_query"])
            return arxiv_answer(
                ("2612.11111v1", "Benchmarking retrieval for LLM agents",
                 "We measure how agents use retrieval.", 1),
            )
        response = mock.MagicMock()
        response.json.return_value = {"data": {"limit_remaining": 4.5}}
        return response

    def fake_post(self, url, **kwargs):
        if "serper" in url:
            self.searches.append(kwargs["json"]["q"])
            if not self.serper_credits:
                return FakeResponse(400, {"message": "Not enough credits"})
            return news_answer(
                article("OpenAI ships new agents SDK", "https://openai.com/blog/sdk"),
                article("Anthropic explains agent evaluation harness", "https://anthropic.com/eval"),
            )
        prompt = kwargs["json"]["messages"][0]["content"]
        self.prompts.append(prompt)
        if prompt.startswith("Write a very short one-line summary"):
            return chat_answer("ملخص البوست")
        return chat_answer("نص البوست الجديد.")

    def run_main(self, *argv, env=None, smtp=None):
        smtp = smtp or mock.MagicMock()
        with mock.patch.dict(os.environ, dict(self.ENV, **(env or {}))), \
                mock.patch("main.load_env_file"), \
                mock.patch("requests.post", side_effect=self.fake_post), \
                mock.patch("requests.get", side_effect=self.fake_get), \
                mock.patch("time.sleep"), \
                mock.patch("smtplib.SMTP", smtp), \
                mock.patch("builtins.print") as printed:
            code = main.main(["--config", self.config_path, *argv])
        self.output = "\n".join(" ".join(str(a) for a in c.args) for c in printed.call_args_list)
        self.smtp = smtp
        return code

    def saved(self):
        return json.loads(read_text(self.memory_path))

    def test_normal_run_emails_then_remembers(self):
        self.assertEqual(self.run_main(), 0)
        # The already-used OpenAI story is skipped; the Anthropic one is chosen.
        self.assertIn("Skipped (same link as post #2)", self.output)
        message = self.smtp.return_value.send_message.call_args.args[0]
        self.assertEqual(message["Subject"], "LinkedIn Post: Anthropic explains agent evaluation harness")
        body = message.get_payload(decode=True).decode("utf-8")
        self.assertIn("نص البوست الجديد\n\nhttps://anthropic.com/eval\n\n#AI", body)
        last = self.saved()[-1]
        self.assertEqual(last["post_number"], 3)
        self.assertEqual(last["url"], "https://anthropic.com/eval")
        self.assertEqual(last["summary"], "ملخص البوست")
        # The style example from the memory file reached the model.
        self.assertIn("مثال من كتابتي", self.prompts[0])
        self.assertEqual(len(self.searches), 3)
        self.assertFalse(os.path.exists(self.posts_dir))

    def test_dry_run_sends_and_saves_nothing(self):
        self.assertEqual(self.run_main("--dry-run"), 0)
        self.smtp.assert_not_called()
        self.assertEqual(len(self.saved()), 2)
        self.assertIn("نص البوست الجديد", self.output)

    def test_dry_run_from_the_github_form(self):
        self.assertEqual(self.run_main(env={"AGENT_MODE": "dry-run"}), 0)
        self.smtp.assert_not_called()
        self.assertEqual(len(self.saved()), 2)

    def test_no_email_still_remembers(self):
        self.assertEqual(self.run_main("--no-email"), 0)
        self.smtp.assert_not_called()
        self.assertEqual(len(self.saved()), 3)

    def test_email_turned_off_in_config(self):
        self.config_path = self.write_config("[email]\nenabled = false\n")
        self.assertEqual(self.run_main(), 0)
        self.smtp.assert_not_called()
        self.assertEqual(len(self.saved()), 3)

    def test_failed_email_fails_the_run_and_keeps_the_topic_free(self):
        smtp = mock.MagicMock()
        smtp.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b"bad")
        self.assertEqual(self.run_main(smtp=smtp), 1)
        self.assertEqual(len(self.saved()), 2)
        self.assertIn("NOT emailed", self.output)

    def test_manual_topic_skips_the_search(self):
        code = self.run_main("--topic", "Why RAG pipelines fail in production", "--url", "https://e.com/rag")
        self.assertEqual(code, 0)
        self.assertEqual(self.searches, [])
        self.assertIn("Why RAG pipelines fail in production", self.prompts[0])
        self.assertEqual(self.saved()[-1]["url"], "https://e.com/rag")

    def test_manual_topic_from_the_github_form(self):
        self.assertEqual(self.run_main(env={"AGENT_TOPIC": "Vector databases compared"}), 0)
        self.assertEqual(self.searches, [])
        self.assertEqual(self.saved()[-1]["title"], "Vector databases compared")

    def test_variants_and_saved_copy(self):
        self.config_path = self.write_config(
            "save_posts = true\n[post]\nvariants = 2\n"
        )
        self.assertEqual(self.run_main(), 0)
        body = self.smtp.return_value.send_message.call_args.args[0].get_payload(decode=True).decode("utf-8")
        self.assertIn("الاختيار 2 من 2", body)
        self.assertEqual(len(self.saved()), 3)  # two drafts, one topic
        files = os.listdir(self.posts_dir)
        self.assertEqual(len(files), 1)

    def test_nothing_new_gives_a_clear_failure(self):
        with open(self.memory_path, "w", encoding="utf-8") as f:
            json.dump(
                [
                    {"post_number": 1, "title": "a", "url": "https://openai.com/blog/sdk"},
                    {"post_number": 2, "title": "b", "url": "https://anthropic.com/eval"},
                ],
                f,
            )
        self.assertEqual(self.run_main(), 1)
        self.assertIn("No new topic found", self.output)
        self.assertEqual(len(self.searches), 6)  # two rounds of three searches
        self.smtp.assert_not_called()

    def test_search_failure_is_explained(self):
        self.serper_credits = False
        self.assertEqual(self.run_main(), 1)
        self.assertIn("Search failed: serper: Serper answered 400: Not enough credits", self.output)
        self.smtp.assert_not_called()
        self.assertEqual(len(self.saved()), 2)

    def test_default_sources_are_free_and_need_no_serper_key(self):
        self.assertEqual(DEFAULTS["search"]["sources"], ["feeds", "arxiv"])
        self.config_path = self.write_config(sources='["feeds", "arxiv"]')
        self.assertEqual(self.run_main(env={"SERPER_API_KEY": ""}), 0)
        self.assertEqual(self.searches, [])
        self.assertEqual(self.arxiv_searches, [])
        # The story already in memory is skipped; a fresh one from a feed is used.
        self.assertIn("Skipped (same link as post #2)", self.output)
        last = self.saved()[-1]
        self.assertIn(last["url"], ("https://news.example/story", "https://lab.example/story"))
        self.assertIn("1M token context window", self.prompts[0])
        self.assertEqual(sorted(self.feed_reads),
                         ["https://lab.example/rss", "https://news.example/feed"])

    def test_arxiv_takes_over_when_every_feed_is_down(self):
        self.feeds_up = False
        self.config_path = self.write_config(sources='["feeds", "arxiv"]')
        self.assertEqual(self.run_main(), 0)
        self.assertIn("feeds is not usable right now", self.output)
        self.assertEqual(self.saved()[-1]["url"], "https://arxiv.org/abs/2612.11111")

    def test_feeds_are_read_only_once_when_nothing_is_new(self):
        with open(self.memory_path, "w", encoding="utf-8") as f:
            json.dump(
                [
                    {"post_number": 1, "title": "a", "url": "https://openai.com/blog/sdk"},
                    {"post_number": 2, "title": "b", "url": "https://news.example/story"},
                    {"post_number": 3, "title": "c", "url": "https://lab.example/story"},
                ],
                f,
            )
        self.config_path = self.write_config(sources='["feeds"]')
        self.assertEqual(self.run_main(), 1)
        self.assertIn("No new topic found", self.output)
        self.assertEqual(len(self.feed_reads), 2)

    def test_arxiv_takes_over_when_serper_has_no_credits(self):
        self.serper_credits = False
        self.config_path = self.write_config(sources='["serper", "arxiv"]')
        self.assertEqual(self.run_main(), 0)
        self.assertIn("serper is not usable right now: Serper answered 400: Not enough credits",
                      self.output)
        last = self.saved()[-1]
        self.assertEqual(last["title"], "Benchmarking retrieval for LLM agents")
        self.assertEqual(last["url"], "https://arxiv.org/abs/2612.11111")
        # The paper's abstract is what the model writes from.
        self.assertIn("We measure how agents use retrieval.", self.prompts[0])

    def test_arxiv_takes_over_when_there_is_no_serper_key(self):
        self.config_path = self.write_config(sources='["serper", "arxiv"]')
        self.assertEqual(self.run_main(env={"SERPER_API_KEY": ""}), 0)
        self.assertEqual(self.searches, [])
        self.assertEqual(self.saved()[-1]["url"], "https://arxiv.org/abs/2612.11111")

    def test_arxiv_is_not_asked_when_serper_finds_a_topic(self):
        self.config_path = self.write_config(sources='["serper", "arxiv"]')
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.arxiv_searches, [])
        self.assertEqual(self.saved()[-1]["url"], "https://anthropic.com/eval")

    def test_arxiv_only(self):
        self.config_path = self.write_config(sources='["arxiv"]')
        self.assertEqual(self.run_main(env={"SERPER_API_KEY": ""}), 0)
        self.assertEqual(self.searches, [])
        self.assertEqual(len(self.arxiv_searches), 3)

    def test_bad_config_is_explained(self):
        self.config_path = self.write("bad.toml", "[post]\nvariantz = 2\n")
        self.assertEqual(self.run_main(), 1)
        self.assertIn("Settings problem", self.output)
        self.assertIn("variantz", self.output)

    def test_check_reports_each_part(self):
        self.config_path = self.write_config(sources='["feeds", "serper", "arxiv"]')
        code = self.run_main("--check")
        self.assertEqual(code, 0)
        self.assertIn("OK    Search (feeds): 2 of 2 feeds readable", self.output)
        for part in ("Memory", "Style examples", "Search (serper)", "Search (arxiv)",
                     "Writing (OpenRouter)", "Email"):
            self.assertIn(f"OK    {part}", self.output)
        self.assertIn("$4.50", self.output)
        self.smtp.return_value.send_message.assert_not_called()
        self.assertEqual(len(self.saved()), 2)

    def test_check_fails_when_a_part_fails(self):
        smtp = mock.MagicMock()
        smtp.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b"bad")
        code = self.run_main("--check", smtp=smtp)
        self.assertEqual(code, 1)
        self.assertIn("FAIL  Email", self.output)
        self.assertIn("OK    Search (serper)", self.output)

    def test_check_warns_but_passes_when_another_source_works(self):
        self.serper_credits = False
        self.config_path = self.write_config(sources='["serper", "arxiv"]')
        self.assertEqual(self.run_main("--check"), 0)
        self.assertIn("WARN  Search (serper): Serper answered 400: Not enough credits", self.output)
        self.assertIn("OK    Search (arxiv)", self.output)

    def test_check_fails_when_no_source_works(self):
        self.serper_credits = False
        self.assertEqual(self.run_main("--check"), 1)
        self.assertIn("FAIL  Search (serper)", self.output)


if __name__ == "__main__":
    unittest.main()
