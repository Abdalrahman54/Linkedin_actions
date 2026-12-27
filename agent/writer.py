"""Writes the LinkedIn post with a language model through the OpenRouter API."""

import re

import requests

from agent.config import ConfigError, clean_env
from agent.search import error_message

API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Punctuation that ends or splits a sentence. Only removed when followed by a
# space or line end, so "GPT-4.5" and "Node.js" stay intact.
SENTENCE_PUNCTUATION = re.compile(r"[.,;:!?،؛؟…]+(?=\s|$)")
BRACKETS_AND_QUOTES = re.compile(r"[()\[\]{}«»\"“”]")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
HASHTAG_LINE = re.compile(r"((hashtag)?#\w+\s*)+")
LINK_LINE = re.compile(r"https?://\S+")


class WriterError(Exception):
    """No model produced a usable answer."""


class ContentWriter:
    def __init__(self, post_settings, model_settings, api_key=None):
        self.post = post_settings
        self.model = model_settings
        self.api_key = clean_env("OPENROUTER_API_KEY") if api_key is None else api_key
        if not self.api_key:
            raise WriterError("OPENROUTER_API_KEY is not set")

        # The main model first, then the fallbacks, without repeats.
        self.models = []
        for name in [model_settings["name"], *model_settings["fallbacks"]]:
            name = name.strip()
            if name and name not in self.models:
                self.models.append(name)

    # ------------------------------------------------------------------
    # Prompt
    # ------------------------------------------------------------------

    def build_prompt(self, topic, style_examples):
        """The instructions sent to the model, built from the [post] options."""
        if self.post["prompt_file"]:
            return self._custom_prompt(topic, style_examples)

        post = self.post
        mix_english = post["mix_english_terms"]

        rules = [f"Write only in {post['language']}"]
        if mix_english:
            rules.append("Mix technical English terms naturally with the text")
        if style_examples:
            rules.append("Match exactly the users thinking style")
        if post["punctuation"]:
            rules.append("Use normal punctuation")
        else:
            rules += [
                "No punctuation marks at all",
                "No dots",
                "No commas",
                "No semicolons",
                "No brackets",
                "No parentheses",
            ]
        if post["emojis"]:
            rules.append("Use a few emojis only where they add meaning")
        else:
            rules.append("No emojis")
        rules += [
            "No explanations",
            "No extra text",
            "No formatting",
            "No marketing tone",
            "No links",
            "No hashtags",
        ]

        content = [
            "Write about the provided topic only",
            "Do not invent numbers names quotes or results that are not in the topic text",
            "Focus on technical details and new technologies",
            "Go deeper into how things work",
        ]
        if mix_english:
            content.append(
                "Use English technical terms like: model architecture, training, "
                "inference, parameters, tokens, embeddings, fine-tuning, etc"
            )
        content.append("Explain the technical innovation or breakthrough")
        if post["tone"].strip():
            content.append(post["tone"].strip())
        if style_examples:
            content.append("Do not repeat the ideas of the example posts")
        content += [
            "The post must feel human confident and practical",
            f"Write {post['paragraphs']} short paragraphs with technical depth",
        ]

        sections = [
            "You have one task only\nWrite a LinkedIn post",
            "Rules you must follow strictly\n" + "\n".join(rules),
            "Content rules\n" + "\n".join(content),
        ]

        if post["hook"]:
            sections.append(
                "Hook rules\n"
                "The first paragraph must be a strong hook\n"
                "Start with a bold observation or industry shift\n"
                "Make the reader stop scrolling\n"
                "Challenge a common assumption\n"
                "Do not ask questions\n"
                "Do not use hype marketing language\n"
                "Make it feel like insider engineering insight"
            )

        if post["extra_instructions"].strip():
            sections.append("Extra instructions\n" + post["extra_instructions"].strip())

        if style_examples:
            sections.append(
                "Writing style examples\n"
                "These posts were written by the user\n"
                "Use them only to understand how the user thinks and writes\n"
                "Do not copy them\n"
                "Do not mention them\n"
                "The rules above always win over the examples\n\n"
                + self._format_examples(style_examples)
            )

        topic_lines = ["Topic", topic["title"]]
        if topic.get("snippet"):
            topic_lines.append(topic["snippet"])
        if topic.get("source"):
            topic_lines.append(f"Published by {topic['source']}")
        sections.append("\n".join(topic_lines))

        sections.append("Output\nReturn only the final post text\nNothing else")
        return "\n\n".join(sections)

    @staticmethod
    def _format_examples(style_examples):
        return "\n\n".join(
            f"Example {number}\n{text}"
            for number, text in enumerate(style_examples, start=1)
        )

    def _custom_prompt(self, topic, style_examples):
        """Fill the placeholders of the user's own prompt file."""
        path = self.post["prompt_file"]
        try:
            with open(path, "r", encoding="utf-8") as f:
                template = f.read()
        except OSError as e:
            raise ConfigError(f"[post] prompt_file could not be read: {e}") from e

        values = {
            "{language}": self.post["language"],
            "{topic_title}": topic["title"],
            "{topic_snippet}": topic.get("snippet", ""),
            "{source_link}": topic.get("link", ""),
            "{style_examples}": self._format_examples(style_examples),
        }
        for placeholder, value in values.items():
            template = template.replace(placeholder, value)
        return template

    # ------------------------------------------------------------------
    # Talking to OpenRouter
    # ------------------------------------------------------------------

    def _request(self, model, prompt, temperature, max_tokens):
        """Ask one model. Returns (text, finish_reason) or raises WriterError."""
        try:
            response = requests.post(
                API_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=60,
            )
        except requests.RequestException as e:
            raise WriterError(f"could not reach OpenRouter: {e}") from e

        if response.status_code != 200:
            raise WriterError(f"HTTP {response.status_code}: {error_message(response)}")

        try:
            data = response.json()
        except ValueError as e:
            raise WriterError("OpenRouter sent an unreadable answer") from e

        # OpenRouter can report a provider failure inside a 200 answer.
        if data.get("error") or not data.get("choices"):
            raise WriterError(error_message(response))

        choice = data["choices"][0]
        text = (choice.get("message", {}).get("content") or "").strip()
        return text, choice.get("finish_reason")

    def _chat(self, prompt, temperature, max_tokens):
        """Try the main model, then each fallback, until one answers."""
        errors = []
        for model in self.models:
            try:
                text, finish_reason = self._request(model, prompt, temperature, max_tokens)
            except WriterError as e:
                errors.append(f"{model}: {e}")
                continue

            if not text:
                errors.append(f"{model}: empty answer (finish reason: {finish_reason})")
                continue

            if finish_reason == "length":
                print(
                    f"      Note: the answer hit the {max_tokens}-token limit and may be "
                    "cut short. Raise [model] max_tokens in config.toml."
                )
            if model != self.models[0]:
                print(f"      Note: '{self.models[0]}' failed, used fallback '{model}'")
                print(f"            Reason: {errors[0]}")
            return text

        raise WriterError(" | ".join(errors))

    def check(self):
        """Send a tiny request to the main model to prove key, credits and model work."""
        self._request(self.models[0], "Reply with the single word OK", 0, 64)
        return self.models[0]

    # ------------------------------------------------------------------
    # Post and summary
    # ------------------------------------------------------------------

    def clean_post(self, text):
        """Enforce the formatting options on the model's answer."""
        text = text.strip()

        # Some models wrap the answer in a code block.
        if text.startswith("```"):
            text = re.sub(r"^```[^\n]*\n?", "", text)
            text = re.sub(r"\n?```\s*$", "", text)

        # Links and hashtags are added by assemble(), so drop any the model
        # appended on its own.
        lines = text.strip().splitlines()
        while lines:
            last = lines[-1].strip()
            if last and not HASHTAG_LINE.fullmatch(last) and not LINK_LINE.fullmatch(last):
                break
            lines.pop()
        text = "\n".join(lines)

        if not self.post["punctuation"]:
            text = SENTENCE_PUNCTUATION.sub("", text)
            text = BRACKETS_AND_QUOTES.sub("", text)
        if not self.post["emojis"]:
            text = EMOJI.sub("", text)

        # Tidy spaces left behind, keeping the blank lines between paragraphs.
        text = "\n".join(re.sub(r"[ \t]{2,}", " ", line).strip() for line in text.splitlines())
        return re.sub(r"\n{3,}", "\n\n", text).strip()

    def assemble(self, body, source_link):
        """Post body, then the source link, then the hashtags."""
        parts = [body]
        if self.post["include_source_link"] and source_link:
            parts.append(source_link)
        hashtags = " ".join(
            tag if tag.startswith("#") else "#" + tag
            for tag in (t.strip() for t in self.post["hashtags"])
            if tag
        )
        if hashtags:
            parts.append(hashtags)
        return "\n\n".join(parts)

    def generate_post(self, topic, style_examples):
        """Write one complete post about `topic`. Raises WriterError on failure."""
        prompt = self.build_prompt(topic, style_examples)
        answer = self._chat(prompt, self.model["temperature"], self.model["max_tokens"])
        body = self.clean_post(answer)
        if not body:
            raise WriterError("the model's answer was empty after cleaning")
        return self.assemble(body, topic.get("link", ""))

    def generate_summary(self, post_content, topic_title):
        """A one-line summary for the memory file. Falls back to the title."""
        prompt = (
            "Write a very short one-line summary of the main angle of this LinkedIn post\n"
            "Write it in the same language as the post\n"
            "Return only the summary line\n\n"
            f"Post\n{post_content}"
        )
        try:
            summary = self._chat(prompt, 0.5, 300)
        except WriterError as e:
            print(f"      Could not generate a summary, using the title instead ({e})")
            return topic_title
        return " ".join(summary.split())
