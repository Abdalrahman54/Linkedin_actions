"""Settings for the agent.

Every option has a default in DEFAULTS below, so `config.toml` only needs to
contain the options you want to change. Unknown names are rejected instead of
ignored, so a typo in `config.toml` shows up as a clear error.
"""

import copy
import os

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - older Python
    try:
        import tomli as tomllib
    except ModuleNotFoundError:
        tomllib = None


class ConfigError(Exception):
    """config.toml cannot be read or contains an invalid value."""


DEFAULTS = {
    "search": {
        # Where to look, in order. The next source is used when one fails or
        # has nothing new.
        "sources": ["feeds", "arxiv"],
        # News feeds (RSS/Atom) read by the "feeds" source.
        "feeds": [
            "https://openai.com/news/rss.xml",
            "https://deepmind.google/blog/rss.xml",
            "https://research.google/blog/rss/",
            "https://blog.google/technology/ai/rss/",
            "https://huggingface.co/blog/feed.xml",
            "https://www.microsoft.com/en-us/research/feed/",
            "https://aws.amazon.com/blogs/machine-learning/feed/",
            "https://github.blog/ai-and-ml/feed/",
            "https://feed.infoq.com/ai-ml-data-eng/",
            "https://thenewstack.io/category/ai/feed/",
            "https://the-decoder.com/feed/",
            "https://techcrunch.com/category/artificial-intelligence/feed/",
            "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
            "https://arstechnica.com/ai/feed/",
            "https://www.technologyreview.com/topic/artificial-intelligence/feed",
        ],
        # Search phrases for "arxiv" and "serper". A few are picked at random
        # on every run.
        "queries": [
            "new NLP models",
            "LLMs breakthrough",
            "AI agents updates",
            "LLM tokenization",
            "transformer models",
            "large language models",
            "embedding models",
            "fine tuning LLMs",
            "generative AI news",
        ],
        "queries_per_run": 3,
        "type": "news",
        "freshness": "week",
        "results_per_query": 10,
        "country": "us",
        "language": "en",
        "arxiv_categories": ["cs.CL", "cs.AI", "cs.LG"],
        # One random angle is added to each search phrase. Empty list = off.
        "angles": [
            "performance bottlenecks",
            "architecture decisions",
            "scaling challenges",
            "latency optimization",
            "production failures",
            "cost efficiency",
            "enterprise integration",
            "security risks",
            "evaluation strategies",
            "memory management",
        ],
        "trusted_domains": [
            "arxiv.org",
            "github.com",
            "huggingface.co",
            "openai.com",
            "anthropic.com",
            "google.com",
            "deepmind.google",
            "microsoft.com",
            "research.",
            "papers.",
            "blog.",
            "techcrunch.com",
            "theverge.com",
            "venturebeat.com",
            "arstechnica.com",
            "wired.com",
            "technologyreview.com",
            "infoq.com",
            "mit.edu",
            "stanford.edu",
        ],
        "trusted_only": False,
        "blocked_domains": [],
        "required_keywords": [
            "AI",
            "LLM",
            "LLMs",
            "NLP",
            "GPT",
            "model",
            "models",
            "agent",
            "agents",
            "machine learning",
            "neural",
            "transformer",
            "transformers",
            "embedding",
            "embeddings",
            "fine-tuning",
        ],
        "min_title_words": 3,
    },
    "post": {
        "language": "Egyptian Arabic",
        "mix_english_terms": True,
        "tone": "Make it feel like an engineer talking to engineers",
        "paragraphs": "4-5",
        "punctuation": False,
        "emojis": False,
        "hook": True,
        "hashtags": ["#AI", "#NLP", "#LLMs", "#MachineLearning"],
        "include_source_link": True,
        "variants": 1,
        "extra_instructions": "",
        "prompt_file": "",
    },
    "model": {
        "name": "google/gemini-3-flash-preview",
        "fallbacks": ["google/gemini-3.1-flash-lite"],
        "temperature": 0.7,
        "max_tokens": 1000,
    },
    "memory": {
        "file": "data/used_topics.txt",
        "similarity_threshold": 0.7,
        "style_file": "data/style_examples.txt",
        "style_examples": 2,
    },
    "email": {
        "enabled": True,
        "subject_prefix": "LinkedIn Post",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
    },
    "output": {
        "save_posts": False,
        "posts_dir": "data/posts",
    },
}

# Options that only accept one of a fixed set of values.
CHOICES = {
    ("search", "type"): ("news", "web"),
    ("search", "freshness"): ("day", "week", "month", "year", "any"),
}

# List options whose entries must come from a fixed set of values.
LIST_CHOICES = {
    ("search", "sources"): ("feeds", "arxiv", "serper"),
}

# Options that must stay inside a range (inclusive).
RANGES = {
    ("search", "queries_per_run"): (1, 20),
    ("search", "results_per_query"): (1, 10),
    ("search", "min_title_words"): (1, 20),
    ("post", "variants"): (1, 5),
    ("model", "temperature"): (0, 2),
    ("model", "max_tokens"): (100, 8000),
    ("memory", "similarity_threshold"): (0, 1),
    ("memory", "style_examples"): (0, 10),
    ("email", "smtp_port"): (1, 65535),
}

# Lists that make no sense when empty.
NON_EMPTY = {("search", "queries"), ("search", "sources")}


def clean_env(name):
    """Read an environment variable, dropping stray spaces and quotes."""
    return os.getenv(name, "").strip().strip('"').strip("'")


def _type_name(default):
    if isinstance(default, bool):
        return "true or false"
    if isinstance(default, int):
        return "a whole number"
    if isinstance(default, float):
        return "a number"
    if isinstance(default, list):
        return 'a list of texts, like ["a", "b"]'
    return "text in quotes"


def _has_right_type(value, default):
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(default, float):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    return isinstance(value, str)


def _validate(section, key, value):
    default = DEFAULTS[section][key]
    name = f"[{section}] {key}"

    # `paragraphs = 4` is as clear as `paragraphs = "4"`, so accept both.
    if (section, key) == ("post", "paragraphs") and isinstance(value, int) \
            and not isinstance(value, bool):
        value = str(value)

    if not _has_right_type(value, default):
        raise ConfigError(f"{name} must be {_type_name(default)}, got {value!r}")

    choices = CHOICES.get((section, key))
    if choices and value not in choices:
        raise ConfigError(
            f"{name} must be one of: {', '.join(choices)} (got {value!r})"
        )

    allowed = LIST_CHOICES.get((section, key))
    if allowed:
        for entry in value:
            if entry not in allowed:
                raise ConfigError(
                    f"{name} can only contain: {', '.join(allowed)} (got {entry!r})"
                )

    limits = RANGES.get((section, key))
    if limits and not limits[0] <= value <= limits[1]:
        raise ConfigError(
            f"{name} must be between {limits[0]} and {limits[1]} (got {value!r})"
        )

    if (section, key) in NON_EMPTY and not any(v.strip() for v in value):
        raise ConfigError(f"{name} needs at least one entry")

    return value


def load_config(path="config.toml", must_exist=False):
    """Return the full settings: defaults overlaid with the values in `path`."""
    settings = copy.deepcopy(DEFAULTS)

    if not os.path.exists(path):
        if must_exist:
            raise ConfigError(f"Config file not found: {path}")
        return settings

    if tomllib is None:
        raise ConfigError(
            "Reading config.toml needs Python 3.11 or newer "
            "(or run: pip install tomli)"
        )

    try:
        with open(path, "rb") as f:
            user_settings = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path} is not valid TOML: {e}") from e

    for section, values in user_settings.items():
        if section not in DEFAULTS:
            raise ConfigError(
                f"Unknown section [{section}] in {path}. "
                f"Valid sections: {', '.join(DEFAULTS)}"
            )
        if not isinstance(values, dict):
            raise ConfigError(
                f"'{section}' in {path} must be a section header written as [{section}]"
            )
        for key, value in values.items():
            if key not in DEFAULTS[section]:
                raise ConfigError(
                    f"Unknown option '{key}' in [{section}] of {path}. "
                    f"Valid options: {', '.join(DEFAULTS[section])}"
                )
            settings[section][key] = _validate(section, key, value)

    return settings
