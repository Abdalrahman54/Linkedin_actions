"""The agent's memory: which topics were already posted, and your style examples."""

import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit

# Words too common to say anything about what a title is about.
STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "up", "about", "new", "latest", "how", "what", "why",
    "ai", "model",
}


class MemoryFileError(Exception):
    """The memory file exists but cannot be read as a JSON list."""


def normalize_url(url):
    """Reduce a link to a form where two links to the same page compare equal."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    query = urlencode(
        [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith("utm_")]
    )
    path = parts.path.rstrip("/")
    return host + path + ("?" + query if query else "")


def normalize_title(title):
    """Lowercase a title and drop the "..." search engines add when they cut it."""
    title = re.sub(r"(\.{3}|…)\s*$", "", (title or "").strip())
    return re.sub(r"\s+", " ", title).strip().lower()


def keywords(title):
    """The meaningful words of a title: longer than 3 letters, not stop words."""
    return {
        word
        for word in re.findall(r"\w+", (title or "").lower())
        if len(word) > 3 and word not in STOP_WORDS
    }


class Memory:
    def __init__(self, filepath="data/used_topics.txt", similarity_threshold=0.7):
        self.filepath = filepath
        self.similarity_threshold = similarity_threshold
        self._ensure_file_exists()

    def _ensure_file_exists(self):
        folder = os.path.dirname(self.filepath)
        if folder:
            os.makedirs(folder, exist_ok=True)
        if not os.path.exists(self.filepath):
            self._write([])

    def _write(self, entries):
        # Write to a temporary file first so a crash cannot leave half a file.
        temp_path = self.filepath + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, self.filepath)

    def load_all(self):
        """Every entry in the memory file, oldest first."""
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                entries = json.load(f)
        except json.JSONDecodeError as e:
            # Stopping here matters: carrying on with an empty list would make
            # the next save overwrite the whole history.
            raise MemoryFileError(
                f"{self.filepath} is not valid JSON ({e}). Fix the file or "
                "restore it from git history before running again."
            ) from e
        if not isinstance(entries, list):
            raise MemoryFileError(f"{self.filepath} must contain a JSON list")
        return [entry for entry in entries if isinstance(entry, dict)]

    def topics(self):
        """Entries for posts the agent generated."""
        return [entry for entry in self.load_all() if "title" in entry]

    def legacy_style_examples(self):
        """Example posts stored in the memory file (the original layout).

        Older versions kept the user's own posts as the first entries of the
        memory file, under `post_summary`. They are still read so existing
        setups keep working; `data/style_examples.txt` is the newer home.
        """
        return [
            entry["post_summary"].strip()
            for entry in self.load_all()
            if isinstance(entry.get("post_summary"), str) and entry["post_summary"].strip()
        ]

    def find_duplicate(self, title, url=""):
        """Return a short reason if this topic was already used, else None."""
        new_url = normalize_url(url)
        new_title = normalize_title(title)
        new_words = keywords(new_title)

        for entry in self.topics():
            number = entry.get("post_number", "?")

            if new_url and new_url == normalize_url(entry.get("url", "")):
                return f"same link as post #{number}"

            old_title = normalize_title(entry.get("title", ""))
            if new_title and new_title == old_title:
                return f"same title as post #{number}"

            # Titles with fewer than two meaningful words cannot be compared
            # word by word; the exact-title check above covers them.
            old_words = keywords(old_title)
            if len(new_words) < 2 or len(old_words) < 2:
                continue

            similarity = len(new_words & old_words) / len(new_words)
            if similarity > self.similarity_threshold:
                return f"{similarity:.0%} similar to post #{number}"

        return None

    def is_topic_used(self, title, url=""):
        return self.find_duplicate(title, url) is not None

    def add_entry(self, title, summary, url=""):
        """Record a generated post so its topic is not picked again."""
        entries = self.load_all()
        new_entry = {
            "post_number": len(entries) + 1,
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "title": title,
            "url": url,
            "summary": summary,
        }
        entries.append(new_entry)
        self._write(entries)
        return new_entry


def load_style_examples(style_file, memory, limit):
    """Up to `limit` posts written by the user, used to imitate their style.

    Reads `style_file` (posts separated by a line of three or more dashes).
    If that file is missing or empty, falls back to the examples stored in the
    memory file by older versions.
    """
    if limit <= 0:
        return []

    examples = []
    if style_file and os.path.exists(style_file):
        with open(style_file, "r", encoding="utf-8") as f:
            text = f.read()
        examples = [part.strip() for part in re.split(r"(?m)^\s*-{3,}\s*$", text)]
        examples = [part for part in examples if part]

    if not examples:
        examples = memory.legacy_style_examples()

    return examples[:limit]
