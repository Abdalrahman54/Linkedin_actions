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


# The sites followed by default. Every address here was read successfully
# and had published within the previous two months when it was added
# (December 2026). A site that stops answering is skipped, never fatal.
DEFAULT_FEEDS = [
    # AI labs and big tech (29)
    "https://openai.com/news/rss.xml",
    "https://deepmind.google/blog/rss.xml",
    "https://research.google/blog/rss/",
    "https://blog.google/technology/ai/rss/",
    "https://cloudblog.withgoogle.com/products/ai-machine-learning/rss/",
    "https://huggingface.co/blog/feed.xml",
    "https://www.microsoft.com/en-us/research/feed/",
    "https://news.microsoft.com/source/topics/ai/feed/",
    "https://azure.microsoft.com/en-us/blog/feed/",
    "https://devblogs.microsoft.com/foundry/feed/",
    "https://devblogs.microsoft.com/semantic-kernel/feed/",
    "https://aws.amazon.com/blogs/machine-learning/feed/",
    "https://www.amazon.science/index.rss",
    "https://github.blog/ai-and-ml/feed/",
    "https://blogs.nvidia.com/feed/",
    "https://developer.nvidia.com/blog/feed",
    "https://machinelearning.apple.com/rss.xml",
    "https://engineering.fb.com/category/ml-applications/feed/",
    "https://research.ibm.com/rss",
    "https://mistral.ai/rss.xml",
    "https://stability.ai/news-updates?format=rss",
    "https://elevenlabs.io/blog/rss.xml",
    "https://allenai.org/rss.xml",
    "https://blog.mozilla.ai/rss/",
    "https://www.salesforce.com/blog/category/ai/feed/",
    "https://engineering.salesforce.com/feed/",
    "https://blogs.cisco.com/ai/feed",
    "https://newsroom.arm.com/feed",
    "https://sierra.ai/rss.xml",
    # AI tools, infrastructure and open source (46)
    "https://www.databricks.com/feed",
    "https://www.snowflake.com/feed/",
    "https://blog.cloudflare.com/tag/ai/rss/",
    "https://www.docker.com/blog/feed/",
    "https://www.redhat.com/en/rss/blog/channel/artificial-intelligence",
    "https://www.digitalocean.com/blog/rss",
    "https://about.gitlab.com/atom.xml",
    "https://stackoverflow.blog/feed/",
    "https://blog.jetbrains.com/ai/feed/",
    "https://pytorch.org/blog/feed.xml",
    "https://blog.tensorflow.org/feeds/posts/default?alt=rss",
    "https://blog.scikit-learn.org/feed.xml",
    "https://ollama.com/blog/rss.xml",
    "https://lmstudio.ai/rss.xml",
    "https://qdrant.tech/blog/index.xml",
    "https://www.pinecone.io/blog/rss.xml",
    "https://weaviate.io/blog/rss.xml",
    "https://redis.io/blog/feed/",
    "https://www.elastic.co/search-labs/rss/feed",
    "https://blog.vespa.ai/feed.xml",
    "https://jina.ai/feed.rss",
    "https://blog.voyageai.com/feed/",
    "https://www.nomic.ai/feed.xml",
    "https://www.together.ai/blog/rss.xml",
    "https://sambanova.ai/blog/rss.xml",
    "https://www.runpod.io/blog/rss.xml",
    "https://modal.com/blog/atom.xml",
    "https://blog.roboflow.com/rss/",
    "https://www.ultralytics.com/blog/rss.xml",
    "https://www.comet.com/site/feed/",
    "https://arize.com/feed/",
    "https://snorkel.ai/feed/",
    "https://www.zenml.io/blog/rss.xml",
    "https://www.fiddler.ai/blog/rss.xml",
    "https://blog.kubeflow.org/feed.xml",
    "https://h2o.ai/blog/feed/",
    "https://pydantic.dev/feed.xml",
    "https://e2b.dev/rss.xml",
    "https://blog.replit.com/feed.xml",
    "https://www.qodo.ai/feed/",
    "https://netflixtechblog.com/feed",
    "https://dropbox.tech/feed",
    "https://medium.com/feed/pinterest-engineering",
    "https://eng.lyft.com/feed",
    "https://engineering.grab.com/feed.xml",
    "https://shopify.engineering/blog.atom",
    # AI news (68)
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://arstechnica.com/ai/feed/",
    "https://www.technologyreview.com/topic/artificial-intelligence/feed",
    "https://the-decoder.com/feed/",
    "https://www.wired.com/feed/tag/ai/latest/rss",
    "https://feed.infoq.com/ai-ml-data-eng/",
    "https://thenewstack.io/category/ai/feed/",
    "https://www.unite.ai/feed/",
    "https://www.marktechpost.com/feed/",
    "https://dailyai.com/feed/",
    "https://analyticsindiamag.com/feed/",
    "https://www.analyticsvidhya.com/feed/",
    "https://www.kdnuggets.com/feed",
    "https://towardsdatascience.com/feed",
    "https://towardsai.net/feed",
    "https://machinelearningmastery.com/feed/",
    "https://aihub.org/feed/",
    "https://gradientflow.com/feed/",
    "https://emerj.com/feed/",
    "https://www.marketingaiinstitute.com/blog/rss.xml",
    "https://www.oreilly.com/radar/feed/index.xml",
    "https://www.theregister.com/software/ai_ml/headlines.atom",
    "https://spectrum.ieee.org/feeds/topic/artificial-intelligence.rss",
    "https://www.zdnet.com/topic/artificial-intelligence/rss.xml",
    "https://www.cnet.com/rss/ai/",
    "https://www.engadget.com/category/ai/feed/",
    "https://gizmodo.com/tech/artificial-intelligence/feed",
    "https://futurism.com/categories/ai-artificial-intelligence/feed",
    "https://www.fastcompany.com/section/artificial-intelligence/rss",
    "https://siliconangle.com/category/ai/feed/",
    "https://www.geekwire.com/tag/ai/feed/",
    "https://www.techrepublic.com/rssfeeds/topic/artificial-intelligence/",
    "https://www.infoworld.com/artificial-intelligence/feed/",
    "https://www.computerworld.com/artificial-intelligence/feed/",
    "https://www.cio.com/artificial-intelligence/feed/",
    "https://www.eweek.com/feed/",
    "https://www.ciodive.com/feeds/news/",
    "https://www.forrester.com/blogs/category/artificial-intelligence-ai/feed/",
    "https://www.techradar.com/feeds/tag/artificial-intelligence",
    "https://www.tomsguide.com/feeds/tag/ai",
    "https://www.tomshardware.com/feeds/tag/artificial-intelligence",
    "https://www.windowscentral.com/feeds/tag/artificial-intelligence",
    "https://www.androidcentral.com/feeds/tag/ai",
    "https://www.itpro.com/feeds/tag/artificial-intelligence",
    "https://www.livescience.com/feeds/tag/artificial-intelligence",
    "https://www.xda-developers.com/feed/tag/ai/",
    "https://9to5google.com/guides/gemini/feed/",
    "https://9to5mac.com/guides/apple-intelligence/feed/",
    "https://www.techzine.eu/feed/",
    "https://www.edge-ai-vision.com/feed/",
    "https://www.govtech.com/artificial-intelligence.rss",
    "https://fedscoop.com/category/ai/feed/",
    "https://www.nextgov.com/rss/artificial-intelligence/",
    "https://www.tahawultech.com/feed/",
    "https://www.scmp.com/rss/36/feed",  # South China Morning Post, tech
    "https://pandaily.com/feed/",
    "https://www.livemint.com/rss/AI",
    "https://www.vox.com/rss/artificial-intelligence/index.xml",
    "https://www.theatlantic.com/feed/channel/technology/",
    "https://theconversation.com/us/topics/artificial-intelligence-ai-90/articles.atom",
    "https://www.sciencedaily.com/rss/computers_math/artificial_intelligence.xml",
    "https://techxplore.com/rss-feed/machine-learning-ai-news/",
    "https://www.sciencenews.org/topic/artificial-intelligence/feed",
    "https://www.quantamagazine.org/tag/artificial-intelligence/feed/",
    "https://singularityhub.com/category/artificial-intelligence/feed/",
    "https://www.freecodecamp.org/news/tag/ai/rss/",
    "https://pyimagesearch.com/feed/",
    # Research groups, universities and AI policy (20)
    "https://bair.berkeley.edu/blog/feed.xml",
    "https://news.mit.edu/rss/topic/artificial-intelligence2",
    "https://news.mit.edu/rss/topic/machine-learning",
    "https://blog.ml.cmu.edu/feed/",
    "https://www.cam.ac.uk/taxonomy/term/51032/feed",  # University of Cambridge, AI news
    "https://www.utoronto.ca/taxonomy/term/1154/feed",  # University of Toronto, AI news
    "https://www.fast.ai/index.xml",
    "https://www.zeta-alpha.com/blog-feed.xml",
    "https://www.alignmentforum.org/feed.xml",
    "https://epoch.ai/atom.xml",
    "https://metr.org/feed.xml",
    "https://redwoodresearch.substack.com/feed",
    "https://blog.ai-futures.org/feed",
    "https://www.planned-obsolescence.org/feed",
    "https://ainowinstitute.org/feed",
    "https://partnershiponai.org/feed/",
    "https://montrealethics.ai/feed/",
    "https://cset.georgetown.edu/feed/",
    "https://newsletter.safe.ai/feed",
    "https://www.aipolicyperspectives.com/feed",
    # Newsletters and expert blogs (61)
    "https://importai.substack.com/feed",
    "https://lastweekin.ai/feed",
    "https://www.latent.space/feed",
    "https://www.interconnects.ai/feed",
    "https://thesequence.substack.com/feed",
    "https://www.oneusefulthing.org/feed",
    "https://www.thealgorithmicbridge.com/feed",
    "https://garymarcus.substack.com/feed",
    "https://thezvi.substack.com/feed",
    "https://www.understandingai.org/feed",
    "https://www.ai-supremacy.com/feed",
    "https://magazine.sebastianraschka.com/feed",
    "https://www.deeplearningweekly.com/feed",
    "https://www.exponentialview.co/feed",
    "https://www.normaltech.ai/feed",
    "https://www.bensbites.com/feed",
    "https://www.hyperdimensional.co/feed",
    "https://www.transformernews.ai/feed",
    "https://cameronrwolfe.substack.com/feed",
    "https://www.artificialintelligencemadesimple.com/feed",
    "https://newsletter.maartengrootendorst.com/feed",
    "https://newsletter.languagemodels.co/feed",
    "https://www.dwarkesh.com/feed",
    "https://www.aitidbits.ai/feed",
    "https://nlp.elvissaravia.com/feed",
    "https://www.ignorance.ai/feed",
    "https://www.llmwatch.com/feed",
    "https://www.newsletter.swirlai.com/feed",
    "https://newsletter.victordibia.com/feed",
    "https://www.turingpost.com/feed",
    "https://alphasignal.ai/feed",
    "https://aiweekly.co/issues.rss",
    "https://www.mindstream.news/feed",
    "https://www.cognitiverevolution.ai/latest/rss/",
    "https://rss.beehiiv.com/feeds/2R3C6Bt5wj.xml",  # The Rundown AI
    "https://rss.beehiiv.com/feeds/N4eCstxvgX.xml",  # The Neuron
    "https://rss.beehiiv.com/feeds/nswNBn2yqy.xml",  # The Deep View
    "https://www.louisbouchard.ai/rss.xml",
    "https://medium.com/feed/@odsc",  # Open Data Science
    "https://simonwillison.net/atom/everything/",
    "https://eugeneyan.com/rss/",
    "https://hamel.dev/index.xml",
    "https://www.philschmid.de/rss",
    "https://www.dbreunig.com/feed.xml",
    "https://minimaxir.com/index.xml",
    "https://lucumr.pocoo.org/feed.atom",
    "https://addyo.substack.com/feed",
    "https://martinfowler.com/feed.atom",
    "https://newsletter.pragmaticengineer.com/feed",
    "https://www.strangeloopcanon.com/feed",
    "https://www.argmin.net/feed",
    "https://windowsontheory.org/feed/",
    "https://www.bigtechnology.com/feed",
    "https://www.platformer.news/rss/",
    "https://stratechery.com/feed/",
    "https://newsletter.semianalysis.com/feed",
    "https://spyglass.org/rss/",
    "https://www.newcomer.co/feed",
    "https://sources.news/feed",
    "https://www.wheresyoured.at/rss/",
    "https://www.bloodinthemachine.com/feed",
]


DEFAULTS = {
    "search": {
        # Where to look, in order. The next source is used when one fails or
        # has nothing new.
        "sources": ["feeds", "arxiv"],
        # News feeds (RSS/Atom) read by the "feeds" source.
        "feeds": DEFAULT_FEEDS,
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
            "A.I.",
            "LLM",
            "LLMs",
            "NLP",
            "GPT",
            "ChatGPT",
            "Gemini",
            "Claude",
            "OpenAI",
            "Anthropic",
            "model",
            "models",
            "agent",
            "agents",
            "chatbot",
            "chatbots",
            "machine learning",
            "deep learning",
            "generative",
            "neural",
            "transformer",
            "transformers",
            "embedding",
            "embeddings",
            "fine-tuning",
            "inference",
            "RAG",
            "multimodal",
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
