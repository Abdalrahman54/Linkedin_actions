"""AI LinkedIn Agent.

Finds a fresh AI topic, writes a LinkedIn post about it in your style, and
emails you the draft. Run `python main.py --help` for the options, and see
config.toml for everything else you can change.
"""

import argparse
import sys

import requests

from agent import delivery
from agent.config import ConfigError, clean_env, load_config
from agent.memory import Memory, MemoryFileError, load_style_examples
from agent.search import SearchEngine, SearchError
from agent.writer import ContentWriter, WriterError

# How many batches of searches to try before giving up on finding a new topic.
SEARCH_ROUNDS = 2


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Draft a LinkedIn post about a fresh AI topic and email it to you."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="search and write, then only print the post: no email, nothing saved",
    )
    parser.add_argument(
        "--no-email",
        action="store_true",
        help="do everything except sending the email",
    )
    parser.add_argument(
        "--topic",
        default="",
        help="write about this topic instead of searching for one",
    )
    parser.add_argument(
        "--url",
        default="",
        help="source link to put under the post when using --topic",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="test the API keys, the model and the email login, then stop",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="path of the settings file (default: config.toml)",
    )
    args = parser.parse_args(argv)

    # The "Run workflow" form on GitHub passes its fields as environment variables.
    mode = clean_env("AGENT_MODE").lower()
    if mode == "dry-run":
        args.dry_run = True
    elif mode == "check":
        args.check = True
    args.topic = args.topic.strip() or clean_env("AGENT_TOPIC")
    args.url = args.url.strip() or clean_env("AGENT_TOPIC_URL")
    return args


def load_env_file():
    """Read a local .env file when python-dotenv is installed (local runs only)."""
    try:
        from dotenv import load_dotenv
    except ModuleNotFoundError:
        return
    load_dotenv()


def run_check(config):
    """Test every external piece and report what works. Returns an exit code."""
    print("\nChecking your setup (nothing is posted or emailed)\n")
    all_ok = True

    def report(name, ok, detail):
        nonlocal all_ok
        all_ok = all_ok and ok
        print(f"  {'OK  ' if ok else 'FAIL'}  {name}: {detail}")

    def check_source(source):
        """(works, detail) for one topic source."""
        try:
            return True, SearchEngine(config["search"], source).check()
        except SearchError as e:
            return False, str(e)

    try:
        memory = Memory(config["memory"]["file"], config["memory"]["similarity_threshold"])
        examples = load_style_examples(
            config["memory"]["style_file"], memory, config["memory"]["style_examples"]
        )
        report("Memory", True, f"{len(memory.topics())} past topic(s) in {memory.filepath}")
        report(
            "Style examples",
            bool(examples),
            f"{len(examples)} example post(s) found"
            if examples
            else f"none found - add your own posts to {config['memory']['style_file']}",
        )
    except MemoryFileError as e:
        report("Memory", False, str(e))

    results = [(source, *check_source(source)) for source in config["search"]["sources"]]
    any_source_works = any(works for _, works, _ in results)
    for source, works, detail in results:
        if works or not any_source_works:
            report(f"Search ({source})", works, detail)
        else:
            # Not fatal: the agent moves on to the next source in the list.
            print(f"  WARN  Search ({source}): {detail}")
            print("        The agent still runs, using the other source(s) instead.")

    try:
        writer = ContentWriter(config["post"], config["model"])
        model = writer.check()
        report("Writing (OpenRouter)", True, f"key works and model '{model}' answered")
    except WriterError as e:
        report("Writing (OpenRouter)", False, f"model '{config['model']['name']}': {e}")
    else:
        try:
            key_info = requests.get(
                "https://openrouter.ai/api/v1/key",
                headers={"Authorization": f"Bearer {writer.api_key}"},
                timeout=15,
            ).json().get("data", {})
            remaining = key_info.get("limit_remaining")
            if remaining is not None:
                print(f"        Credit left on this key: ${remaining:.2f}")
        except (requests.RequestException, ValueError, TypeError):
            pass  # Extra information only; the test above already passed.

    if config["email"]["enabled"]:
        try:
            count = delivery.check_email_login(config["email"])
            report("Email", True, f"login works, {count} receiver(s) configured")
        except delivery.DeliveryError as e:
            report("Email", False, str(e))
    else:
        print("  SKIP  Email: turned off in config.toml")

    print("\nEverything works." if all_ok else "\nFix the FAIL lines above, then run the check again.")
    return 0 if all_ok else 1


def choose_topic(args, config, memory):
    """The topic to write about, or None when nothing new was found."""
    if args.topic:
        topic = {"title": args.topic, "snippet": "", "link": args.url, "source": ""}
        reason = memory.find_duplicate(topic["title"], topic["link"])
        if reason:
            print(f"      Note: this looks like an earlier topic ({reason}), writing it anyway")
        return topic

    sources = config["search"]["sources"]
    failures = []
    for source in sources:
        print(f"      Source: {source}")
        try:
            engine = SearchEngine(config["search"], source)
            for round_number in range(1, SEARCH_ROUNDS + 1):
                # The first round may add a random angle to each search phrase.
                # If that finds nothing new, the next round searches other
                # phrases as they are.
                candidates = engine.find_topics(use_angles=round_number == 1)
                print(f"      Round {round_number}: {len(candidates)} usable topic(s)")

                for topic in candidates:
                    reason = memory.find_duplicate(topic["title"], topic["link"])
                    if reason is None:
                        return topic
                    print(f"      Skipped ({reason}): {topic['title'][:60]}")

                if engine.exhausted:
                    break
        except SearchError as e:
            # A source that is down or out of credits must not stop the run
            # while another source is still available.
            print(f"      {source} is not usable right now: {e}")
            failures.append(f"{source}: {e}")

    if len(failures) == len(sources):
        raise SearchError(" | ".join(failures))
    return None


def run(args, config):
    """One full run. Returns an exit code."""
    dry_run = args.dry_run
    send_mail = config["email"]["enabled"] and not args.no_email and not dry_run

    print("\n[1/5] Loading memory and style examples...")
    memory = Memory(config["memory"]["file"], config["memory"]["similarity_threshold"])
    style_examples = load_style_examples(
        config["memory"]["style_file"], memory, config["memory"]["style_examples"]
    )
    print(f"      {len(memory.topics())} past topic(s), {len(style_examples)} style example(s)")
    if not style_examples:
        print(f"      Tip: add your own posts to {config['memory']['style_file']} "
              "so the agent can copy your style")

    print("[2/5] Choosing a topic...")
    topic = choose_topic(args, config, memory)
    if topic is None:
        print("\nNo new topic found: every result was already used or filtered out.")
        print("In config.toml, add sites to [search] feeds or set freshness = \"month\".")
        return 1
    print(f"      Topic: {topic['title']}")
    if topic.get("link"):
        print(f"      Link:  {topic['link']}")

    variants = config["post"]["variants"]
    print(f"[3/5] Writing {variants} draft(s) with {config['model']['name']}...")
    writer = ContentWriter(config["post"], config["model"])
    posts = [writer.generate_post(topic, style_examples) for _ in range(variants)]

    print("[4/5] Summarizing for the memory file...")
    summary = writer.generate_summary(posts[0], topic["title"])
    print(f"      {summary[:80]}")

    print("\n" + "=" * 60)
    for number, post in enumerate(posts, start=1):
        print(f"FINAL POST {number} of {len(posts)}" if len(posts) > 1 else "FINAL POST")
        print("=" * 60)
        print(post)
        print("=" * 60)

    if dry_run:
        print("\nDry run: no email sent and nothing saved.")
        return 0

    print("\n[5/5] Delivering...")
    delivery.write_run_summary(posts, topic)

    if send_mail:
        subject = f"{config['email']['subject_prefix']}: {topic['title']}"
        try:
            delivery.send_email(
                config["email"], subject, delivery.build_email_body(posts, topic, summary)
            )
        except delivery.DeliveryError as e:
            # The topic is not saved, so the next run can try it again.
            print(f"      Email failed: {e}")
            print("\nThe post above was written but NOT emailed.")
            return 1
        print("      Email sent")
    else:
        print("      Email skipped")

    if config["output"]["save_posts"]:
        print(f"      Saved a copy to {delivery.save_post(config['output'], posts, topic)}")

    memory.add_entry(topic["title"], summary, topic.get("link", ""))
    print("      Topic saved to memory")
    print("\nDone.")
    return 0


def main(argv=None):
    # Arabic text and symbols must not crash consoles that are not UTF-8.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    load_env_file()
    args = parse_args(argv)

    print("=" * 60)
    print("AI LinkedIn Agent")
    print("=" * 60)

    try:
        config = load_config(args.config or "config.toml", must_exist=args.config is not None)
        if args.check:
            return run_check(config)
        return run(args, config)
    except ConfigError as e:
        print(f"\nSettings problem: {e}")
    except MemoryFileError as e:
        print(f"\nMemory problem: {e}")
    except SearchError as e:
        print(f"\nSearch failed: {e}")
        print('Tip: sources = ["feeds", "arxiv"] in config.toml uses only free sources '
              "that need no key")
    except WriterError as e:
        print(f"\nWriting failed: {e}")
        print("Check OPENROUTER_API_KEY, your credits on https://openrouter.ai, "
              "and the model name in config.toml")
    return 1


if __name__ == "__main__":
    sys.exit(main())
