# AI LinkedIn Agent

[English](README.md) | **العربية**

كل يوم يبحث هذا الـ Agent عن جديد في مجال الذكاء الاصطناعي، ويكتب عنه بوست LinkedIn **بأسلوبك أنت في الكتابة**، ثم يرسل لك المسودة على البريد الإلكتروني. أنت تقرأ، تعدّل ما تريد، وتنشر بنفسك.

- يكتب **باللهجة المصرية** افتراضيًا، ويمكن تغييرها لأي لغة أو لهجة.
- يتعلم أسلوبك من بوستات كتبتها أنت.
- يتذكر كل موضوع استخدمه، فلا يكرر نفسه.
- يعمل تلقائيًا على **GitHub Actions**. لا تحتاج سيرفر ولا جهازًا مفتوحًا.
- **مصادر المواضيع مجانية**: الـ feeds الإخبارية لأكثر من 200 موقع عن الـ AI، وأبحاث arXiv، بدون أي مفتاح بحث. الجزء الوحيد المدفوع هو موديل الـ AI، وتكلفته أقل من سنت أمريكي واحد للبوست.
- كل شيء قابل للتعديل من ملف واحد هو [config.toml](config.toml) بدون تعديل الكود.

> الـ Agent **لا ينشر على LinkedIn أبدًا**. هو فقط يرسل لك مسودة على البريد.

---

## المحتويات

- [كيف يعمل](#كيف-يعمل)
- [شكل المسودة](#شكل-المسودة)
- [الإعداد على GitHub](#الإعداد-على-github-حوالي-10-دقائق)
- [التشغيل على جهازك](#التشغيل-على-جهازك)
- [الخيارات](#الخيارات)
- [موعد التشغيل](#موعد-التشغيل)
- [الذاكرة](#الذاكرة)
- [التكلفة](#التكلفة)
- [حل المشاكل](#حل-المشاكل)
- [حماية المفاتيح](#حماية-المفاتيح)
- [بنية المشروع](#بنية-المشروع)

---

## كيف يعمل

```mermaid
flowchart LR
    A[Search for<br>fresh AI topics] --> B{Used<br>before?}
    B -- yes --> A
    B -- no --> C[Write the post<br>in your style]
    C --> D[Email you<br>the draft]
    D --> E[Save the topic<br>to memory]
```

1. **البحث.** يقرأ الـ feeds الإخبارية لمواقع الـ AI التي تتابعها: [أكثر من 200 موقع افتراضيًا](#المواقع-التي-يتابعها)، من OpenAI و Google DeepMind إلى TechCrunch و MIT. وإذا لم يجد فيها جديدًا يبحث في أحدث الأبحاث المنشورة على [arXiv](https://arxiv.org). المصدران مجانيان ولا يحتاجان أي مفتاح.
2. **التصفية.** يستبعد الأخبار البعيدة عن الموضوع، والمواقع المحظورة، والعناوين القصيرة مثل "News".
3. **مراجعة الذاكرة.** يتخطى أي موضوع سبق نشره (نفس الرابط، أو نفس العنوان، أو عنوان شديد التشابه).
4. **الكتابة.** موديل AI (عن طريق [OpenRouter](https://openrouter.ai)) يكتب البوست ملتزمًا بقواعدك ومقلدًا أسلوب بوستاتك.
5. **الإرسال.** تصلك المسودة على البريد. رابط المصدر والهاشتاجات يضيفها البرنامج نفسه وليس الموديل، فتكون صحيحة دائمًا.
6. **الحفظ.** يُسجَّل الموضوع في الذاكرة حتى لا يُختار مرة أخرى.

إذا فشل إرسال البريد **لا** يُحفظ الموضوع، فتُعاد المحاولة في التشغيل التالي.

## شكل المسودة

```
جملة افتتاحية قوية

ثلاث أو أربع فقرات قصيرة فيها التفاصيل التقنية
مكتوبة بأسلوبك

https://link-to-the-source

#AI #NLP #LLMs #MachineLearning
```

بالإعدادات الافتراضية يكون النص باللهجة المصرية مع المصطلحات التقنية بالإنجليزية، بدون علامات ترقيم وبدون emojis.

---

## الإعداد على GitHub (حوالي 10 دقائق)

### 1. اعمل Fork للمشروع

اضغط **Fork** أعلى الصفحة. أصبحت لديك نسختك الخاصة.

### 2. جهّز المفاتيح

| اسم الـ Secret | ما هو | من أين تحصل عليه | مطلوب؟ |
|---|---|---|---|
| `OPENROUTER_API_KEY` | يسمح للـ Agent باستخدام موديل AI للكتابة | [openrouter.ai/keys](https://openrouter.ai/keys) | **نعم** |
| `SENDER_EMAIL` | بريد Gmail الذي يرسل المسودة | حسابك على Gmail | **نعم** |
| `SENDER_PASSWORD` | **App Password** من Gmail (16 حرفًا)، وليس كلمة مرورك العادية | [طريقة إنشائه](https://support.google.com/accounts/answer/185833). يجب تفعيل التحقق بخطوتين | **نعم** |
| `RECEIVER_EMAIL` | البريد الذي تستقبل عليه المسودة. يمكن أن يكون نفس البريد. لأكثر من بريد افصل بينها بفاصلة | — | **نعم** |
| `SERPER_API_KEY` | بحث Google، مصدر إضافي مدفوع | [serper.dev](https://serper.dev) | لا. فقط إذا أضفت `"serper"` إلى `sources` |

### 3. أضفها في GitHub

في نسختك: **Settings ← Secrets and variables ← Actions ← New repository secret**. أضف كل اسم من الجدول كما هو مكتوب بالضبط مع قيمته.

### 4. اجعله خاصًا بك

- **أسلوبك.** افتح [data/style_examples.txt](data/style_examples.txt) واستبدل محتواه بـ 2 إلى 5 بوستات كتبتها **أنت**. ضع سطرًا يحتوي على `---` فقط بين كل بوست والآخر.
- **ذاكرتك.** افتح [data/used_topics.txt](data/used_topics.txt) واستبدل كل محتواه بـ `[]`. هذا الملف هو سجل صاحب المشروع الأصلي.
- **مواقعك وتفضيلاتك.** اختياري: عدّل [config.toml](config.toml) لاختيار المواقع التي تتابعها واللغة والنبرة وغيرها. راجع قسم [الخيارات](#الخيارات).

### 5. فعّل التشغيل التلقائي

افتح تبويب **Actions** واضغط **"I understand my workflows, go ahead and enable them"**. الـ workflows تكون متوقفة في أي Fork جديد.

### 6. جرّبه

**Actions ← Daily LinkedIn Agent ← Run workflow** ثم اختر الـ mode:

1. `check` أولًا. يختبر كل مفتاح وتسجيل الدخول للبريد ويطبع `OK` أو `WARN` أو `FAIL` لكل جزء. لا يكتب ولا يرسل شيئًا.
2. `dry-run` بعده. يكتب بوست حقيقي ويعرضه في صفحة التشغيل. بدون بريد وبدون حفظ.
3. `post` عندما تكون راضيًا. هذا ما يعمله التشغيل اليومي.

لقراءة النتيجة افتح الـ run. البوست يظهر في صفحة الملخص وفي خطوة **Run LinkedIn Agent**.

---

## التشغيل على جهازك

تحتاج Python 3.11 أو أحدث.

```bash
git clone https://github.com/YOUR-USERNAME/Linkedin_actions.git
cd Linkedin_actions
pip install -r requirements.txt
```

انسخ الملف `.env.example` باسم `.env` واملأ مفاتيحك، ثم:

```bash
python main.py --check      # اختبار المفاتيح وتسجيل الدخول للبريد
python main.py --dry-run    # كتابة بوست وطباعته بدون إرسال أي شيء
python main.py              # التشغيل الحقيقي: كتابة وإرسال وحفظ
```

---

## الخيارات

### طرق التشغيل

| الأمر | على GitHub (نموذج "Run workflow") | ماذا يحدث |
|---|---|---|
| `python main.py` | mode: `post` | بحث عن موضوع، كتابة، إرسال بريد، حفظ في الذاكرة |
| `python main.py --dry-run` | mode: `dry-run` | بحث وكتابة ثم طباعة فقط. بدون بريد وبدون حفظ |
| `python main.py --check` | mode: `check` | اختبار المفاتيح والموديل وتسجيل الدخول للبريد |
| `python main.py --no-email` | — | كل شيء ما عدا البريد |
| `python main.py --topic "Why RAG fails in production"` | املأ خانة **topic** | تخطي البحث والكتابة عن موضوع تختاره أنت |
| `python main.py --topic "..." --url https://...` | املأ **topic** و **url** | نفس السابق مع وضع رابطك تحت البوست |
| `python main.py --config other.toml` | — | استخدام ملف إعدادات آخر |

يمكن الجمع بين الخيارات، مثل: `python main.py --dry-run --topic "Vector databases compared"`.

### ملف الإعدادات: `config.toml`

افتح [config.toml](config.toml)، غيّر القيمة، واحفظ. كل خيار مشروح داخل الملف. يكفي أن تُبقي السطور التي غيّرتها، وأي خيار غير موجود يأخذ قيمته الافتراضية. إذا أخطأت في كتابة اسم خيار يتوقف التشغيل ويخبرك باسم الخيار الخطأ.

#### `[search]` — من أين تأتي المواضيع

| الخيار | الافتراضي | الوظيفة |
|---|---|---|
| `sources` | `["feeds", "arxiv"]` | مصادر المواضيع بالترتيب. `feeds` = الـ feeds الإخبارية للمواقع التي تحددها (مجاني). `arxiv` = أحدث الأبحاث (مجاني). `serper` = بحث Google (مدفوع ويحتاج مفتاحًا). إذا فشل مصدر أو لم يجد جديدًا يُستخدم التالي |
| `feeds` | [224 feed لمواقع الـ AI](#المواقع-التي-يتابعها) | المواقع التي تتابعها، بعناوين الـ RSS/Atom feed. **غيّرها لتغيّر ما يكتب عنه الـ Agent** |
| `queries` | 9 عبارات عن الـ AI | عبارات البحث الخاصة بـ `arxiv` و `serper` |
| `queries_per_run` | `3` | عدد العبارات في كل تشغيل (`arxiv` و `serper`). على Serper كل بحث يستهلك credit واحدًا |
| `freshness` | `"week"` | حداثة النتائج: `day` أو `week` أو `month` أو `year` أو `any` |
| `results_per_query` | `10` | عدد النتائج لكل بحث، أو عدد أحدث الأخبار من كل feed (من 1 إلى 10) |
| `type` | `"news"` | خاص بـ Serper. `news` = أخبار، `web` = نتائج Google العادية |
| `country` و `language` | `"us"` و `"en"` | خاص بـ Serper. الدولة واللغة في Google |
| `angles` | 10 زوايا | خاص بـ Serper. تُضاف زاوية عشوائية لكل عبارة (مثل "AI agents updates" + "security risks") للتنويع. `[]` لإيقافها |
| `arxiv_categories` | `["cs.CL", "cs.AI", "cs.LG"]` | خاص بـ arXiv. التخصصات التي يبحث فيها |
| `trusted_domains` | 20 موقعًا | خاص بـ `arxiv` و `serper`: مواضيع هذه المواقع تُختار أولًا. المواقع الموجودة في `feeds` موثوقة دائمًا |
| `trusted_only` | `false` | `true` = استخدام المواقع الموثوقة فقط |
| `blocked_domains` | `[]` | مواقع لا تُستخدم أبدًا |
| `required_keywords` | 29 كلمة عن الـ AI | يجب أن تحتوي النتيجة على واحدة منها على الأقل (AI و LLM و ChatGPT و model و agent وغيرها). `[]` لقبول كل شيء |
| `min_title_words` | `3` | تخطي النتائج ذات العناوين القصيرة جدًا |

#### المواقع التي يتابعها

قائمة `feeds` الافتراضية فيها **224 feed من أكثر من 200 موقع مختلف**. تُقرأ كلها في كل تشغيل، ويستغرق ذلك نحو دقيقة. القائمة الكاملة في [config.toml](config.toml)، ومقسّمة كالتالي:

| المجموعة | عدد الـ feeds | أمثلة |
|---|---|---|
| معامل الـ AI والشركات الكبرى | 29 | OpenAI و Google DeepMind و Google Research و Hugging Face و Microsoft Research و AWS و NVIDIA و Apple و Meta و IBM و Mistral |
| أدوات الـ AI والبنية التحتية والـ open source | 46 | Databricks و Cloudflare و PyTorch و TensorFlow و Ollama و Pinecone و Qdrant و Weaviate و Docker و GitLab و Netflix |
| أخبار الـ AI | 68 | TechCrunch و The Verge و Ars Technica و MIT Technology Review و Wired و The Decoder و InfoQ و MarkTechPost و IEEE Spectrum و ZDNET |
| مجموعات البحث والجامعات وسياسات الـ AI | 20 | Berkeley BAIR و MIT News و CMU و Cambridge و Toronto و METR و Epoch AI و AI Now و CSET |
| النشرات البريدية ومدونات الخبراء | 61 | Import AI و Last Week in AI و Latent Space و The Sequence و One Useful Thing و Simon Willison و Sebastian Raschka |

كل عنوان تم اختباره في ديسمبر 2026: الموقع استجاب، وكان قد نشر شيئًا خلال الشهرين السابقين. المواقع تتغير، وبعضها سيتوقف مع الوقت. هذا لا يضر: الـ feed الذي لا يستجيب يتم تخطيه ويظهر اسمه في الـ log هكذا `skipped: ...`. احذف سطره من `feeds` إذا استمر في الفشل.

المواقع التي ليس لها feed خاص (مثل Anthropic) لا يمكن إضافتها. أخبارها تصل إلى الـ Agent عن طريق المواقع الإخبارية.

#### `[post]` — طريقة كتابة البوست

| الخيار | الافتراضي | الوظيفة |
|---|---|---|
| `language` | `"Egyptian Arabic"` | أي لغة أو لهجة: `"English"` أو `"Modern Standard Arabic"` أو `"Saudi Arabic"` ... |
| `mix_english_terms` | `true` | إبقاء المصطلحات التقنية بالإنجليزية داخل النص |
| `tone` | مهندس يكلم مهندسين | جملة واحدة تصف نبرة البوست |
| `paragraphs` | `"4-5"` | عدد الفقرات: رقم مثل `"3"` أو مدى مثل `"4-5"` |
| `punctuation` | `false` | `false` = بدون علامات ترقيم نهائيًا، وأي علامة يضيفها الموديل تُحذف |
| `emojis` | `false` | السماح بالـ emojis |
| `hook` | `true` | بداية قوية تجعل القارئ يتوقف |
| `hashtags` | `#AI #NLP #LLMs #MachineLearning` | تُضاف في آخر سطر. `[]` لحذفها |
| `include_source_link` | `true` | وضع رابط المصدر تحت البوست. الرابط موجود في البريد في كل الأحوال |
| `variants` | `1` | عدد المسودات المختلفة لنفس الموضوع (من 1 إلى 5) لتختار الأفضل |
| `extra_instructions` | `""` | أي تعليمات إضافية بكلامك العادي |
| `prompt_file` | `""` | متقدم: الـ prompt الخاص بك. راجع الأسفل |

#### `[model]` — الموديل الذي يكتب

| الخيار | الافتراضي | الوظيفة |
|---|---|---|
| `name` | `"google/gemini-3-flash-preview"` | أي موديل من [openrouter.ai/models](https://openrouter.ai/models) |
| `fallbacks` | `["google/gemini-3.1-flash-lite"]` | تُجرَّب بالترتيب إذا فشل الموديل الأساسي |
| `temperature` | `0.7` | 0 = متوقَّع، وكلما زاد زاد الإبداع (من 0 إلى 2) |
| `max_tokens` | `1000` | الحد الأقصى لطول الرد |

#### `[memory]` — التكرار والأسلوب

| الخيار | الافتراضي | الوظيفة |
|---|---|---|
| `file` | `"data/used_topics.txt"` | ملف تسجيل المواضيع المستخدمة |
| `similarity_threshold` | `0.7` | درجة التشابه التي يُعتبر عندها العنوان مكررًا. الأقل = أكثر صرامة (من 0 إلى 1) |
| `style_file` | `"data/style_examples.txt"` | بوستاتك، يفصل بينها سطر `---` |
| `style_examples` | `2` | عدد البوستات التي يراها الموديل. `0` = بدون تقليد أسلوب |

#### `[email]` و `[output]` — التسليم

| الخيار | الافتراضي | الوظيفة |
|---|---|---|
| `[email] enabled` | `true` | `false` = بدون بريد. البوست يظهر في سجل التشغيل |
| `[email] subject_prefix` | `"LinkedIn Post"` | عنوان الرسالة يكون: `<prefix>: <عنوان الموضوع>` |
| `[email] smtp_host` و `smtp_port` | Gmail و `587` | غيّرهما لمزوّد بريد آخر. المنفذ `465` يستخدم SSL |
| `[output] save_posts` | `false` | `true` = حفظ كل بوست كملف داخل المشروع أيضًا |
| `[output] posts_dir` | `"data/posts"` | مكان حفظ هذه الملفات |

### أمثلة جاهزة

**الكتابة بالإنجليزية مع علامات الترقيم**

```toml
[post]
language = "English"
mix_english_terms = false
punctuation = true
```

**الكتابة عن مجال آخر** (مثال: الأمن السيبراني)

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

**ثلاث مسودات تختار منها الأفضل**

```toml
[post]
variants = 3
```

**متابعة موقع آخر.** أضف عنوان الـ feed الخاص به إلى `feeds`. أغلب المواقع لديها feed: ابحث عن رابط RSS، أو جرّب عنوان الموقع متبوعًا بـ `/feed` أو `/rss`. بعدها شغّل `python main.py --check` وسيخبرك كم feed أمكن قراءته.

**متابعة مواقع أقل.** احذف السطور التي لا تريدها من `feeds` في [config.toml](config.toml). مثلًا، أبقِ مجموعة "AI labs and big tech" فقط إذا أردت بوستات عن الإعلانات الرسمية وحدها.

**أخبار فقط بدون أبحاث**

```toml
[search]
sources = ["feeds"]
```

**أبحاث فقط**

```toml
[search]
sources = ["arxiv"]
```

**إضافة بحث Google** (مدفوع). أضف الـ Secret باسم `SERPER_API_KEY` ثم:

```toml
[search]
sources = ["serper", "feeds", "arxiv"]
```

**استخدام موديل مجاني.** اختر أي موديل ينتهي اسمه بـ `:free` من [openrouter.ai/models](https://openrouter.ai/models). الموديلات المجانية أبطأ وعليها حدود استخدام، وجودتها في العربية متفاوتة، فجرّب أولًا بـ `--dry-run`.

```toml
[model]
name = "google/gemma-4-31b-it:free"
```

**وضع الرابط في أول تعليق بنفسك** (الرابط يظل موجودًا في البريد)

```toml
[post]
include_source_link = false
```

**الاحتفاظ بنسخة من كل بوست داخل المشروع**

```toml
[output]
save_posts = true
```

### كتابة الـ prompt الخاص بك

للتحكم الكامل اكتب تعليماتك في ملف نصي وأشر إليه:

```toml
[post]
prompt_file = "my_prompt.txt"
```

هذه الرموز تُستبدل قبل إرسال الـ prompt:

| الرمز | يتحول إلى |
|---|---|
| `{language}` | قيمة الخيار `language` |
| `{topic_title}` | عنوان الموضوع المختار |
| `{topic_snippet}` | وصفه (في arXiv: ملخص البحث) |
| `{source_link}` | رابطه |
| `{style_examples}` | بوستاتك |

مع الـ prompt الخاص بك لا تعمل الخيارات `tone` و `paragraphs` و `hook` و `mix_english_terms` و `extra_instructions` لأنها تخص الـ prompt الجاهز فقط. أما `punctuation` و `emojis` و `hashtags` و `include_source_link` فتظل تعمل لأن البرنامج يطبقها بعد رد الموديل.

---

## موعد التشغيل

يعمل الـ Agent يوميًا الساعة **15:30 UTC**، أي 5:30 مساءً بتوقيت القاهرة (6:30 مساءً في التوقيت الصيفي).

لتغيير الموعد عدّل سطر `cron` في [.github/workflows/daily.yml](.github/workflows/daily.yml). الصيغة هي `دقيقة ساعة يوم شهر يوم-الأسبوع` ودائمًا بتوقيت UTC.

| ما تريده | ما تكتبه |
|---|---|
| كل يوم 06:00 UTC | `'0 6 * * *'` |
| الأحد والثلاثاء والخميس 15:30 UTC | `'30 15 * * 0,2,4'` |
| أيام العمل فقط 07:15 UTC | `'15 7 * * 1-5'` |

معلومتان مهمتان عن مواعيد GitHub:

- **التشغيل يتأخر.** GitHub يؤجل المهام المجدولة وقت الضغط. في سجل هذا المشروع نفسه بدأ التشغيل متأخرًا من دقائق قليلة إلى عدة ساعات عن الموعد.
- **يتوقف تلقائيًا.** في المشاريع العامة يوقف GitHub الجدولة بعد 60 يومًا بدون أي نشاط في المشروع. الـ Agent السليم يحفظ الذاكرة يوميًا وهذا يُحسب نشاطًا. لكن إذا فشل التشغيل 60 يومًا تتوقف الجدولة ويجب تفعيلها من جديد من تبويب Actions.

## الذاكرة

الملف [data/used_topics.txt](data/used_topics.txt) هو قائمة بكل بوست كتبه الـ Agent: الرقم، التاريخ، العنوان، الرابط، وملخص من سطر واحد. على GitHub يحفظ الـ workflow هذا الملف بعد كل تشغيل.

يُتخطى الموضوع الجديد إذا كان له:

- **نفس الرابط** لبوست سابق، أو
- **نفس العنوان**، أو
- **عنوان مشابه**: أكثر من 70% من كلماته المهمة ظهرت في عنوان واحد سابق (الخيار `similarity_threshold`).

للسماح بإعادة استخدام مواضيع قديمة احذف سجلاتها من الملف. وللبدء من جديد استبدل المحتوى بـ `[]`.

بوستاتك موجودة في [data/style_examples.txt](data/style_examples.txt). إذا كان الملف غير موجود أو فارغًا يستخدم الـ Agent الأمثلة التي كانت النسخ القديمة تحفظها في أول ملف الذاكرة.

## التكلفة

الشيء الوحيد الذي له تكلفة هو موديل الـ AI.

| الخدمة | التكلفة |
|---|---|
| **GitHub Actions** | مجاني للمشاريع العامة |
| **الـ feeds الإخبارية و arXiv** | مجاني، بدون حساب وبدون مفتاح |
| **Gmail** | مجاني |
| **OpenRouter** | الدفع حسب الاستخدام. بالموديل الافتراضي يكلف البوست الواحد أقل من سنت أمريكي واحد، أي حوالي 0.15 دولار شهريًا للنشر اليومي (أسعار ديسمبر 2026: 0.50 دولار لكل مليون input token و 3 دولارات لكل مليون output token). الموديلات المنتهية بـ `:free` بدون تكلفة |
| **Serper** (اختياري وغير مفعّل افتراضيًا) | مدفوع. الحساب الجديد يحصل على رصيد مجاني لمرة واحدة (2,500 بحث وقت كتابة هذا الملف) وهو **لا يتجدد**. هذا المشروع كان يعتمد على Serper في البداية وتوقف عن العمل يوم انتهى الرصيد، ولهذا أصبح الافتراضي هو المصادر المجانية |

راجع الأسعار الحالية على [openrouter.ai/models](https://openrouter.ai/models) و [serper.dev](https://serper.dev).

## حل المشاكل

ابدأ بـ `python main.py --check` (أو mode `check` على GitHub) فهو يخبرك أي جزء فيه المشكلة.

| ما تراه | معناه | الحل |
|---|---|---|
| `skipped: some-site.com answered 429` (أو 403 أو 503 أو `could not reach` أو `took too long`) | موقع واحد رفض الطلب أو متوقف حاليًا | لا شيء. تُستخدم بقية الـ feeds. إذا فشل موقع كل يوم احذفه من `feeds` |
| `Search failed: ...` | كل المصادر في `sources` فشلت | اقرأ السبب بعد اسم كل مصدر. غالبًا مشكلة في الشبكة: أعد التشغيل |
| `serper is not usable right now: ... Not enough credits` | رصيد Serper انتهى | احذف `"serper"` من `sources` أو اشترِ رصيدًا. الـ Agent يكمل بالمصادر الأخرى في كل الأحوال |
| `Writing failed: ... HTTP 402` | لا يوجد رصيد في OpenRouter | أضف رصيدًا على openrouter.ai أو استخدم موديل `:free` |
| `Writing failed: ... HTTP 404` أو `No endpoints found` | اسم الموديل خطأ أو الموديل أُلغي | اختر اسمًا حاليًا من [openrouter.ai/models](https://openrouter.ai/models) وضعه في `[model] name` |
| `Writing failed: ... HTTP 401` | المفتاح `OPENROUTER_API_KEY` خطأ | أنشئ مفتاحًا جديدًا وحدّث الـ Secret |
| `Email failed: the mail server rejected the login` | نوع كلمة مرور Gmail خطأ | `SENDER_PASSWORD` يجب أن يكون **App Password** مع تفعيل التحقق بخطوتين |
| `No new topic found` | كل ما وُجد مستخدم من قبل | أضف مواقع إلى `feeds` أو اجعل `freshness = "month"` |
| `Settings problem: Unknown option ...` | خطأ إملائي في `config.toml` | صحّح الاسم المذكور في الرسالة |
| `Memory problem: ... is not valid JSON` | ملف الذاكرة عُدّل بشكل خطأ | أصلح الملف أو استرجعه من سجل المشروع |
| البوست مقطوع في منتصف الجملة | الرد وصل للحد الأقصى للطول | ارفع قيمة `[model] max_tokens` |
| لا يوجد أي تشغيل | الجدولة توقفت بعد 60 يومًا بدون نشاط، أو لم تُفعَّل في الـ Fork | تبويب Actions ← Daily LinkedIn Agent ← **Enable workflow** |
| فشل خطوة **Commit memory updates** | الـ job غير مسموح له بالـ push | Settings ← Actions ← General ← Workflow permissions ← **Read and write permissions** |

## حماية المفاتيح

- المفاتيح وكلمات المرور مكانها **GitHub Secrets** أو ملف `.env` على جهازك فقط. لا تكتبها في أي ملف ترفعه. الملف `.env` مستبعد من git عن قصد.
- إذا ظهر مفتاح أو App Password في مشروع عام فإن **حذف الملف لا يكفي**: يظل موجودًا في السجل وفي كل Fork. ألغِه وأنشئ واحدًا جديدًا. إلغاء App Passwords في Gmail من [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
- الـ App Password يعطي صلاحية الدخول على بريدك. استخدم واحدًا خاصًا بهذا الـ Agent فقط حتى تستطيع إلغاءه دون التأثير على أي شيء آخر.

## بنية المشروع

```
.
├── main.py                      نقطة البداية وخيارات سطر الأوامر
├── config.toml                  كل الإعدادات مع شرحها
├── requirements.txt
├── .env.example                 نموذج للمفاتيح على جهازك
├── agent/
│   ├── config.py                قراءة config.toml والقيم الافتراضية وكشف الأخطاء الإملائية
│   ├── search.py                البحث عن المواضيع (feeds و arXiv و Serper) وتصفيتها
│   ├── memory.py                تذكّر المواضيع المستخدمة وتحميل أمثلة أسلوبك
│   ├── writer.py                بناء الـ prompt واستدعاء الموديل وتنظيف الرد
│   └── delivery.py              البريد والنسخ المحفوظة وملخص التشغيل على GitHub
├── data/
│   ├── used_topics.txt          الذاكرة (تتحدث تلقائيًا)
│   └── style_examples.txt       بوستاتك
├── tests/
│   └── test_agent.py            اختبارات لا تحتاج مفاتيح ولا إنترنت
└── .github/workflows/daily.yml  الجدولة اليومية
```

لتشغيل الاختبارات بعد تعديل الكود:

```bash
python -m unittest discover tests
```

## الدعم الفني

لو عندك مشكلة افتح Issue في الريبو وأرفق ناتج الأمر `python main.py --check`.
