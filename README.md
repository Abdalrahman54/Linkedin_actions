# AI LinkedIn Agent

**English** | [العربية](README.ar.md)

Every day this agent finds something new in AI, writes a LinkedIn post about it **in your own writing style**, and emails you the draft. You read it, fix what you want, and post it yourself.

- Writes in **Egyptian Arabic** by default. Any language or dialect works.
- Learns your style from posts you wrote.
- Remembers every topic it used, so it does not repeat itself.
- Runs by itself on **GitHub Actions**. No server, nothing to keep open.
- **Free topic sources**: the news feeds of more than 200 AI sites, plus arXiv papers. No search key needed. The only paid part is the AI model, at well under one US cent per post.
- Everything is adjustable from one file, [config.toml](config.toml), without touching code.

> The agent **never posts to LinkedIn**. It only sends you a draft by email.

---

## Contents

- [How it works](#how-it-works)
- [What a draft looks like](#what-a-draft-looks-like)
- [Set it up on GitHub](#set-it-up-on-github-about-10-minutes)
- [Run it on your computer](#run-it-on-your-computer)
- [Options](#options)
  - [Ways to run](#ways-to-run)
  - [Settings file](#settings-file-configtoml)
  - [Recipes](#recipes)
  - [Writing your own prompt](#writing-your-own-prompt)
- [Schedule](#schedule)
- [Memory](#memory)
- [What it costs](#what-it-costs)
- [Troubleshooting](#troubleshooting)
- [Keeping your keys safe](#keeping-your-keys-safe)
- [Project layout](#project-layout)

---

## How it works

```mermaid
flowchart LR
    A[Search for<br>fresh AI topics] --> B{Used<br>before?}
    B -- yes --> A
    B -- no --> C[Write the post<br>in your style]
    C --> D[Email you<br>the draft]
    D --> E[Save the topic<br>to memory]
```

1. **Search.** It reads the news feeds of the AI sites you follow: [more than 200 by default](#the-sites-it-follows), from OpenAI and Google DeepMind to TechCrunch and MIT. If none of them has anything new, it looks at the newest research papers on [arXiv](https://arxiv.org). Both are free and need no key.
2. **Filter.** Off-topic stories, blocked sites and titles like "News" are dropped.
3. **Check memory.** Anything already posted (same link, same title, or a very similar title) is skipped.
4. **Write.** An AI model (through [OpenRouter](https://openrouter.ai)) writes the post, following your rules and imitating your example posts.
5. **Deliver.** The draft is emailed to you. The source link and hashtags are added by the program, not by the model, so they are always correct.
6. **Remember.** The topic is saved so it is never picked again.

If the email cannot be sent, the topic is **not** saved, so the next run tries again.

## What a draft looks like

```
A strong opening line

Three or four short paragraphs with the technical details
written in your style

https://link-to-the-source

#AI #NLP #LLMs #MachineLearning
```

With the default settings the text is Egyptian Arabic with English technical terms, and has no punctuation and no emojis.

---

## Set it up on GitHub (about 10 minutes)

### 1. Fork this repository

Click **Fork** at the top of the page. You now have your own copy.

### 2. Get your keys

| Secret name | What it is | Where to get it | Needed? |
|---|---|---|---|
| `OPENROUTER_API_KEY` | Lets the agent use an AI model to write | [openrouter.ai/keys](https://openrouter.ai/keys) | **Yes** |
| `SENDER_EMAIL` | The Gmail address that sends the draft | Your Gmail account | **Yes** |
| `SENDER_PASSWORD` | A Gmail **App Password** (16 letters). Not your normal password | [How to create one](https://support.google.com/accounts/answer/185833). 2-Step Verification must be on | **Yes** |
| `RECEIVER_EMAIL` | Where the draft is sent. Can be the same address. Several addresses: separate with commas | — | **Yes** |
| `SERPER_API_KEY` | Google search, a paid extra source | [serper.dev](https://serper.dev) | No. Only if you add `"serper"` to `sources` |

### 3. Add them to GitHub

In your fork: **Settings → Secrets and variables → Actions → New repository secret**. Add each name from the table exactly as written, with its value.

### 4. Make it yours

- **Your style.** Open [data/style_examples.txt](data/style_examples.txt) and replace its content with 2 to 5 posts **you** wrote. Put a line containing only `---` between posts.
- **Your memory.** Open [data/used_topics.txt](data/used_topics.txt) and replace everything with `[]`. That file is the previous owner's history.
- **Your sites and preferences.** Optional: edit [config.toml](config.toml) to choose the sites to follow, the language, the tone and more. See [Options](#options).

### 5. Turn on the schedule

Open the **Actions** tab and click **"I understand my workflows, go ahead and enable them"**. Forks start with workflows turned off.

### 6. Test it

**Actions → Daily LinkedIn Agent → Run workflow.** Choose a mode:

1. `check` first. It tests each key and the email login and prints `OK`, `WARN` or `FAIL` for each. Nothing is written or sent.
2. `dry-run` next. It writes a real post and shows it on the run page. No email, nothing saved.
3. `post` when you are happy. This is what the schedule runs every day.

To read the result, open the run. The post is shown on the summary page and in the **Run LinkedIn Agent** step.

---

## Run it on your computer

You need Python 3.11 or newer.

```bash
git clone https://github.com/YOUR-USERNAME/Linkedin_actions.git
cd Linkedin_actions
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your keys. Then:

```bash
python main.py --check      # test keys and email login
python main.py --dry-run    # write a post and print it, send nothing
python main.py              # the real thing: write, email, remember
```

---

## Options

### Ways to run

| Command | On GitHub ("Run workflow" form) | What happens |
|---|---|---|
| `python main.py` | mode: `post` | Find a topic, write, email, save to memory |
| `python main.py --dry-run` | mode: `dry-run` | Find a topic and write. Print only. No email, nothing saved |
| `python main.py --check` | mode: `check` | Test keys, model and email login. Writes nothing |
| `python main.py --no-email` | — | Everything except the email |
| `python main.py --topic "Why RAG fails in production"` | fill in **topic** | Skip the search and write about your topic |
| `python main.py --topic "..." --url https://...` | fill in **topic** and **url** | Same, with your link under the post |
| `python main.py --config other.toml` | — | Use a different settings file |

Flags can be combined, for example `python main.py --dry-run --topic "Vector databases compared"`.

### Settings file: `config.toml`

Open [config.toml](config.toml), change a value, save. Every option is explained inside the file. You only need to keep the lines you change; anything missing uses the default. If you misspell an option, the run stops and tells you which one.

#### `[search]` — where topics come from

| Option | Default | What it does |
|---|---|---|
| `sources` | `["feeds", "arxiv"]` | Where to look, in order. `feeds` = news feeds of the sites you list (free). `arxiv` = newest research papers (free). `serper` = Google search (paid, needs a key). If one fails or has nothing new, the next is used |
| `feeds` | [224 feeds of AI sites](#the-sites-it-follows) | The sites to follow, as RSS/Atom feed addresses. **Change these to change what the agent writes about** |
| `queries` | 9 AI phrases | Search phrases for `arxiv` and `serper` |
| `queries_per_run` | `3` | How many phrases to search each run (`arxiv` and `serper`). On Serper, each search costs 1 credit |
| `freshness` | `"week"` | How recent results must be: `day`, `week`, `month`, `year`, `any` |
| `results_per_query` | `10` | Results per search, or newest stories per feed (1–10) |
| `type` | `"news"` | Serper only. `news` = news articles, `web` = normal Google results |
| `country`, `language` | `"us"`, `"en"` | Serper only. Google region and language |
| `angles` | 10 angles | Serper only. One random angle is added to each phrase ("AI agents updates" + "security risks") for variety. `[]` turns it off |
| `arxiv_categories` | `["cs.CL", "cs.AI", "cs.LG"]` | arXiv only. Subject areas to search |
| `trusted_domains` | 20 sites | For `arxiv` and `serper`: topics from these sites are picked first. Sites in `feeds` always count as trusted |
| `trusted_only` | `false` | `true` = use only trusted sites |
| `blocked_domains` | `[]` | Sites to never use |
| `required_keywords` | 29 AI words | A result must mention at least one of these (AI, LLM, ChatGPT, model, agent, ...). `[]` keeps everything |
| `min_title_words` | `3` | Skip results with very short titles |

#### The sites it follows

The default `feeds` list has **224 feeds from more than 200 different sites**. All of them are read on every run, which takes about a minute. The full list is in [config.toml](config.toml), grouped like this:

| Group | Feeds | Examples |
|---|---|---|
| AI labs and big tech | 29 | OpenAI, Google DeepMind, Google Research, Hugging Face, Microsoft Research, AWS, NVIDIA, Apple, Meta, IBM, Mistral |
| AI tools, infrastructure and open source | 46 | Databricks, Cloudflare, PyTorch, TensorFlow, Ollama, Pinecone, Qdrant, Weaviate, Docker, GitLab, Netflix |
| AI news | 68 | TechCrunch, The Verge, Ars Technica, MIT Technology Review, Wired, The Decoder, InfoQ, MarkTechPost, IEEE Spectrum, ZDNET |
| Research groups, universities and AI policy | 20 | Berkeley BAIR, MIT News, CMU, Cambridge, Toronto, METR, Epoch AI, AI Now, CSET |
| Newsletters and expert blogs | 61 | Import AI, Last Week in AI, Latent Space, The Sequence, One Useful Thing, Simon Willison, Sebastian Raschka |

Every address was tested in December 2026: it answered, and the site had published something in the previous two months. Sites change, so some will stop working over time. That is harmless: a feed that does not answer is skipped and named in the log as `skipped: ...`. Delete its line from `feeds` if it keeps failing.

Sites with no feed of their own (Anthropic, for example) cannot be listed. Their news still reaches the agent through the news sites.

#### `[post]` — how the post is written

| Option | Default | What it does |
|---|---|---|
| `language` | `"Egyptian Arabic"` | Any language or dialect: `"English"`, `"Modern Standard Arabic"`, `"Saudi Arabic"`, ... |
| `mix_english_terms` | `true` | Keep technical words in English inside the text |
| `tone` | engineer to engineers | One sentence describing the voice |
| `paragraphs` | `"4-5"` | How many paragraphs: `"3"` or a range like `"4-5"` |
| `punctuation` | `false` | `false` = no punctuation at all. Any the model adds is removed |
| `emojis` | `false` | Allow emojis |
| `hook` | `true` | Open with a strong first line |
| `hashtags` | `#AI #NLP #LLMs #MachineLearning` | Added on the last line. `[]` for none |
| `include_source_link` | `true` | Put the source link under the post. The link is in the email either way |
| `variants` | `1` | Number of different drafts for the same topic (1–5). You pick the best |
| `extra_instructions` | `""` | Anything else, in plain words |
| `prompt_file` | `""` | Advanced: your own prompt. See [below](#writing-your-own-prompt) |

#### `[model]` — which AI writes

| Option | Default | What it does |
|---|---|---|
| `name` | `"google/gemini-3-flash-preview"` | Any model from [openrouter.ai/models](https://openrouter.ai/models) |
| `fallbacks` | `["google/gemini-3.1-flash-lite"]` | Tried in order when the main model fails |
| `temperature` | `0.7` | 0 = predictable, higher = more creative (0–2) |
| `max_tokens` | `1000` | Upper limit on the answer length |

#### `[memory]` — repeats and style

| Option | Default | What it does |
|---|---|---|
| `file` | `"data/used_topics.txt"` | Where used topics are recorded |
| `similarity_threshold` | `0.7` | How similar a title must be to count as a repeat. Lower = stricter (0–1) |
| `style_file` | `"data/style_examples.txt"` | Your own posts, separated by `---` lines |
| `style_examples` | `2` | How many of them the model sees. `0` = no style imitation |

#### `[email]` and `[output]` — delivery

| Option | Default | What it does |
|---|---|---|
| `[email] enabled` | `true` | `false` = no email. The post still appears in the run log |
| `[email] subject_prefix` | `"LinkedIn Post"` | Subject is `<prefix>: <topic title>` |
| `[email] smtp_host`, `smtp_port` | Gmail, `587` | Change for another mail provider. Port `465` uses SSL |
| `[output] save_posts` | `false` | `true` = also save each post as a file in the repository |
| `[output] posts_dir` | `"data/posts"` | Where those files go |

### Recipes

**Write in English with normal punctuation**

```toml
[post]
language = "English"
mix_english_terms = false
punctuation = true
```

**Write about a different field** (example: cybersecurity)

```toml
[search]
feeds = [
    "https://krebsonsecurity.com/feed/",
    "https://www.bleepingcomputer.com/feed/",
    "https://feeds.feedburner.com/TheHackersNews",
]
queries = ["ransomware", "zero-day vulnerability", "malware detection"]
required_keywords = ["security", "vulnerability", "attack", "breach", "malware", "ransomware"]
arxiv_categories = ["cs.CR"]

[post]
tone = "Make it feel like a security engineer warning their team"
hashtags = ["#CyberSecurity", "#InfoSec"]
```

**Get three drafts and pick the best**

```toml
[post]
variants = 3
```

**Follow another site.** Add its feed address to `feeds`. Most sites have one: look for an RSS link, or try the site address followed by `/feed` or `/rss`. Run `python main.py --check` afterwards; it tells you how many feeds could be read.

**Follow fewer sites.** Delete the lines you do not want from `feeds` in [config.toml](config.toml). For example, keep only the "AI labs and big tech" group if you want posts about official announcements only.

**Only news, never papers**

```toml
[search]
sources = ["feeds"]
```

**Research papers only**

```toml
[search]
sources = ["arxiv"]
```

**Add Google search** (paid). Add a `SERPER_API_KEY` secret, then:

```toml
[search]
sources = ["serper", "feeds", "arxiv"]
```

**Use a free model.** Pick any model whose name ends in `:free` on [openrouter.ai/models](https://openrouter.ai/models). Free models are slower and rate-limited, and quality in Arabic varies, so test with `--dry-run`.

```toml
[model]
name = "google/gemma-4-31b-it:free"
```

**Put the link in the first comment yourself** (the email still shows it)

```toml
[post]
include_source_link = false
```

**Keep a copy of every post in the repository**

```toml
[output]
save_posts = true
```

### Writing your own prompt

For full control, write your instructions in a text file and point to it:

```toml
[post]
prompt_file = "my_prompt.txt"
```

These placeholders are replaced before the prompt is sent:

| Placeholder | Becomes |
|---|---|
| `{language}` | The `language` option |
| `{topic_title}` | The title of the chosen topic |
| `{topic_snippet}` | Its description (for arXiv: the paper's abstract) |
| `{source_link}` | Its link |
| `{style_examples}` | Your example posts |

With your own prompt, `tone`, `paragraphs`, `hook`, `mix_english_terms` and `extra_instructions` no longer apply, because they only shape the built-in prompt. `punctuation`, `emojis`, `hashtags` and `include_source_link` still apply, because the program enforces them after the model answers.

---

## Schedule

The agent runs every day at **15:30 UTC**, which is 5:30 PM in Cairo (6:30 PM during summer time).

To change it, edit the `cron` line in [.github/workflows/daily.yml](.github/workflows/daily.yml). The format is `minute hour day month weekday`, always in UTC.

| You want | Write |
|---|---|
| Every day at 06:00 UTC | `'0 6 * * *'` |
| Sunday, Tuesday, Thursday at 15:30 UTC | `'30 15 * * 0,2,4'` |
| Weekdays only at 07:15 UTC | `'15 7 * * 1-5'` |

Two things to know about GitHub's scheduler:

- **Runs start late.** GitHub queues scheduled jobs when it is busy. In this repository's own history, runs started anywhere from a few minutes to several hours after the set time.
- **It switches itself off.** In a public repository, GitHub disables a schedule after 60 days with no repository activity. A working agent commits its memory daily, which counts as activity. But if the runs fail for 60 days, the schedule is disabled and must be turned on again from the Actions tab.

## Memory

[data/used_topics.txt](data/used_topics.txt) is a list of every post the agent made: number, date, title, link and a one-line summary. On GitHub, the workflow commits this file after each run.

A new topic is skipped when it has:

- the **same link** as an earlier post, or
- the **same title**, or
- a **similar title**: more than 70% of its important words appeared in one earlier title (`similarity_threshold`).

To let the agent reuse old topics, delete their entries from the file. To start over, replace the content with `[]`.

Your example posts live in [data/style_examples.txt](data/style_examples.txt). If that file is missing or empty, the agent falls back to the examples that older versions stored at the top of the memory file.

## What it costs

The only thing that costs money is the AI model.

| Service | Cost |
|---|---|
| **GitHub Actions** | Free for public repositories |
| **News feeds and arXiv** | Free, no account, no key |
| **Gmail** | Free |
| **OpenRouter** | Pay as you go. With the default model, one post costs well under one US cent, about $0.15 a month for daily posts (prices of December 2026: $0.50 per million input tokens, $3 per million output tokens). Models ending in `:free` cost nothing |
| **Serper** (optional, off by default) | Paid. New accounts get a one-time batch of free searches (2,500 when this was written) that does **not** renew. This project used Serper originally and stopped working the day those ran out, which is why the default is now the free sources |

Check current prices on [openrouter.ai/models](https://openrouter.ai/models) and [serper.dev](https://serper.dev).

## Troubleshooting

Start with `python main.py --check` (or mode `check` on GitHub). It tells you which part is broken.

| What you see | What it means | What to do |
|---|---|---|
| `skipped: some-site.com answered 429` (or 403, 503, `could not reach`, `took too long`) | One site refused the request or is down right now | Nothing. The other feeds are used. If a site fails every day, remove it from `feeds` |
| `Search failed: ...` | Every source in `sources` failed | Read the reason after each source name. It is usually a network problem: run it again |
| `serper is not usable right now: ... Not enough credits` | Your Serper credits are used up | Remove `"serper"` from `sources`, or buy credits. The agent already carries on with the other sources |
| `Writing failed: ... HTTP 402` | No OpenRouter credit | Add credit on openrouter.ai, or switch to a `:free` model |
| `Writing failed: ... HTTP 404` or `No endpoints found` | The model name is wrong or the model was retired | Pick a current name from [openrouter.ai/models](https://openrouter.ai/models) and set `[model] name` |
| `Writing failed: ... HTTP 401` | Wrong `OPENROUTER_API_KEY` | Create a new key and update the secret |
| `Email failed: the mail server rejected the login` | Wrong Gmail password type | `SENDER_PASSWORD` must be an **App Password**, and 2-Step Verification must be on |
| `No new topic found` | Everything found was already used | Add sites to `feeds`, or set `freshness = "month"` |
| `Settings problem: Unknown option ...` | A typo in `config.toml` | Fix the name shown in the message |
| `Memory problem: ... is not valid JSON` | The memory file was edited badly | Fix the file, or restore it from the repository history |
| The post is cut off mid-sentence | The answer hit the length limit | Raise `[model] max_tokens` |
| No runs appear at all | The schedule was disabled after 60 quiet days, or was never enabled in a fork | Actions tab → Daily LinkedIn Agent → **Enable workflow** |
| The step **Commit memory updates** fails | The job is not allowed to push | Settings → Actions → General → Workflow permissions → **Read and write permissions** |

## Keeping your keys safe

- Keys and passwords belong in **GitHub Secrets** or in a local `.env` file. Never write them in any file you commit. `.env` is ignored by git on purpose.
- If a key or App Password ever ends up in a public repository, **deleting the file is not enough**: it stays in the history and in every fork. Revoke it and create a new one. Gmail App Passwords are revoked at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
- An App Password gives access to your mail. Use one made only for this agent, so you can revoke it without affecting anything else.

## Project layout

```
.
├── main.py                      Starts a run, reads the command-line options
├── config.toml                  All settings, with explanations
├── requirements.txt
├── .env.example                 Template for local keys
├── agent/
│   ├── config.py                Reads config.toml, fills in defaults, catches typos
│   ├── search.py                Finds topics (feeds, arXiv, Serper) and filters them
│   ├── memory.py                Remembers used topics, loads your style examples
│   ├── writer.py                Builds the prompt, calls the model, cleans the answer
│   └── delivery.py              Email, saved copies, GitHub run summary
├── data/
│   ├── used_topics.txt          The memory (updated automatically)
│   └── style_examples.txt       Your own posts
├── tests/
│   └── test_agent.py            Tests that need no keys and no internet
└── .github/workflows/daily.yml  The daily schedule
```

To run the tests after changing code:

```bash
python -m unittest discover tests
```

## Help

Something not working? Open an Issue in this repository and include the output of `python main.py --check`.
