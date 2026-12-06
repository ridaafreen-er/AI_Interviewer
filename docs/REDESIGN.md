# Redesign: what changed and why

This document explains the redesign of lockinterview (previously Minterviewer), change by change. For each change it shows **how it worked before**, **what it does now**, and **why**, with the old and new code side by side.

The goals were the ones in the brief:

1. **Stop looking vibe-coded.** One clean, consistent visual system instead of glowing gradients, emoji labels and a "hackathon judges" HUD.
2. **Better questions.** Harder, more realistic interview questions, plus real coding problems (with an API for more).
3. **A faster, smoother interviewer.** Fix the voice flow so it can actually be used for practice interviews.

---

## Contents

1. [At a glance](#1-at-a-glance)
2. [Visual design system](#2-visual-design-system)
3. [Page structure and templates](#3-page-structure-and-templates)
4. [The voice interview flow](#4-the-voice-interview-flow)
5. [Speed](#5-speed)
6. [Question bank and rubrics](#6-question-bank-and-rubrics)
7. [Answer scoring](#7-answer-scoring)
8. [Optional AI feedback](#8-optional-ai-feedback)
9. [Coding practice (new)](#9-coding-practice-new)
10. [Quiz](#10-quiz)
11. [Resume review](#11-resume-review)
12. [Backend clean-up](#12-backend-clean-up)
13. [Files added, changed and removed](#13-files-added-changed-and-removed)
14. [Known limits](#14-known-limits)

---

## 1. At a glance

| Area | Before | After |
| --- | --- | --- |
| Look | Dark glassmorphism, neon blue/red/purple, ~98 distinct hex colours in `style.css`, emoji in labels | Warm paper background, one pine-green accent, three typefaces, components shared by every page |
| CSS | `style.css` (1,334 lines) + `login.css` (373 lines), one-off styles per page | One `static/css/app.css` design system |
| Templates | Four standalone HTML files, each with its own nav | `base.html` layout plus one small template per page |
| Interview questions | 11 questions in 4 topics, each with a keyword list | 48 questions in 6 tracks, each with difficulty, a hint, a plain-language version, a rubric and a follow-up |
| Answering | Every pause in speech was treated as a complete answer | Answer builds up across pauses; submit by button, Ctrl+Enter, saying "I'm done", or an optional silence timer |
| Voice commands | Regex on every utterance: an answer containing "wait" or "simple" was treated as a command | Commands only recognised in short utterances, handled instantly in the browser |
| Barge-in | Any sound while the interviewer spoke cut it off, including its own voice through the speakers | Echo filter ignores the interviewer's own words; real speech still interrupts |
| Voice latency | Each question synthesised on demand | Whole session prefetched at start; browser-voice mode for zero latency |
| Scoring | Confidence = sentiment polarity (TextBlob) | Coverage, structure, depth and delivery, with a hit/miss checklist |
| Coding | Not present | 18 problems with hidden tests, Python + JavaScript in-browser runner, LeetCode daily/random |
| Quiz | 32 easy recall questions, no explanations | 60 screening-level questions with an explanation after each |
| Session data | One global `TELEMETRY` dict shared by all users | Per-session state in the browser; nothing shared between users |

---

## 2. Visual design system

### Before

The old styling was dark "glassmorphism": translucent panels with blur, glowing gradients, and colours picked per component. `style.css` alone used about 98 different hex colours, plus many `rgba()` values.

```css
/* static/style.css (before) */
.icon-btn.mic    { background: #e50914; }
.icon-btn.submit { background: #1f8ef1; }
.icon-btn.next   { background: #ba2ecc; }

.top-bar {
    background: rgba(255, 255, 255, 0.05);
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    box-shadow: 0 4px 30px rgba(0, 0, 0, 0.1);
}
```

Labels mixed emoji and status dots into the text:

```html
<!-- templates/index.html (before) -->
<div id="voice-status-badge" class="status-badge idle">⚪ Idle (Click Start Voice)</div>
<button id="mic-toggle-btn" class="btn-primary-voice">🎤 Start Voice</button>
<span class="dock-label">🛑 Test Real-Time Interruption ("Barge-In")</span>
```

**Why it read as vibe-coded:** every element competed for attention. Red, blue and purple buttons sat side by side, glows and blurs were everywhere, and the emoji made it look like a demo, not a tool. With no shared tokens, every page drifted further apart.

### After

All colour, type and spacing decisions live as CSS variables at the top of `static/css/app.css`:

```css
/* static/css/app.css (after) */
:root {
  --bg: #f6f5f1;          /* warm paper, easier on the eyes than pure white */
  --surface: #ffffff;
  --border: #e3e0d8;

  --ink: #1b1c1e;         /* text: three levels only */
  --ink-2: #4f5155;
  --ink-3: #85878b;

  --accent: #1f5c4f;      /* deep pine: the ONLY brand colour */
  --accent-soft: #e3eeea;

  --good: #2f7a57;  --warn: #9a6512;  --bad: #b0412f;   /* status only */

  --font-sans: "Inter", ...;
  --font-serif: "Instrument Serif", ...;   /* headings and questions */
  --font-mono: "JetBrains Mono", ...;      /* code */
}
```

The rules behind it:

- **One accent colour.** Pine green marks primary actions, focus and progress. Everything else is neutral, so the eye goes where it should.
- **Status colours mean status only.** Green, amber and red appear only for correct/incorrect, scores and difficulty (Easy/Medium/Hard). They're never decoration.
- **Serif for content, sans for interface.** The interview question is set large in Instrument Serif, so it reads like a printed question. Buttons, labels and body text use Inter.
- **Real icons instead of emoji.** One SVG sprite (`templates/_icons.html`) with consistent stroke icons, used via `<svg class="i"><use href="#i-mic"/></svg>`.
- **Shared components:** `.btn` (primary/secondary/ghost), `.card`, `.seg` (segmented control), `.choice` (selectable card), `.pill`, `.progress`, `.meter`, `.callout`, `.toast`. Each page builds from these instead of writing new CSS.
- **Accessible by default:** visible focus rings, `aria-pressed` on toggles, `prefers-reduced-motion` respected, and contrast checked against the paper background.

The logo was redrawn to match: a pine rounded square with four voice bars, replacing the neon mint gradient brain.

---

## 3. Page structure and templates

### Before

Each page (`index.html`, `quiz.html`, `portfolio.html`, `login.html`) was a full standalone HTML document with its own copy of the navigation and inline styles:

```html
<!-- templates/index.html (before) -->
<a href="/interview" class="nav-link" style="opacity: 1; color: #82aaff; font-weight: bold;">🎙️ Voice Studio</a>
<a href="/logout" class="nav-link" id="nav-user-btn" style="color: #cbd5e1; border: 1px solid rgba(105, 151, 255, 0.36); padding: 4px 12px; border-radius: 20px; font-size: 12px;">Sign Out</a>
```

### After

One layout, `templates/base.html`, holds the fonts, the nav, the icon sprite, the toast and the shared script. Pages only fill in blocks:

```html
<!-- templates/coding.html (after) -->
{% extends "base.html" %}
{% block title %}Coding practice{% endblock %}
{% block content %} ... {% endblock %}
```

The active nav item comes from the route (`render_template("coding.html", active="coding")`), and the user's name and initial come from a context processor in `app.py`.

**Why:** a nav change is now one edit instead of four. The pages can't drift apart visually, and there's no inline styling left.

The navigation is now **Interview · Coding · Quiz · Resume**. The old `/portfolio_page` URL redirects to `/resume`, so existing links still work.

---

## 4. The voice interview flow

These are the changes that most affect whether you can use the app for a real practice interview.

### 4.1 An answer is no longer cut off at the first pause

**Before:** the browser's speech recogniser emits a "final" result every time you pause briefly. The old code sent each of those fragments to the server as a complete answer:

```js
// static/voice_controller.js (before)
if (finalTranscript.trim()) {
    this.updateTranscript(finalTranscript.trim(), 'user');
    this.processUserUtterance(finalTranscript.trim());   // <- scored immediately
}
```

So "At my last job... [pause] ...we had an outage" was scored as two separate, very short answers. Each got "your answer was quite brief" feedback, spoken aloud over the candidate.

**After:** fragments are added to the current answer. Nothing is evaluated until you submit:

```js
// static/js/interview.js (after)
appendAnswer(text) {
  if (!this.answerStart) this.answerStart = Date.now();
  this.answerFinal = (this.answerFinal + " " + text.trim()).trim();
  this.answerInterim = "";
  this.updateAnswerUI();
}
```

You submit in any of four ways:

- the **Submit answer** button, or **Ctrl+Enter**
- saying **"I'm done"** or **"that's my answer"**, on its own or at the end of a sentence
- the optional **"Submit when I pause"** setting: after about 4 seconds of silence, once the answer has at least 12 words. A thin progress line shows the countdown, and speaking again cancels it.

**Why:** real answers have pauses. The interviewer should wait for the whole answer, like a person would.

### 4.2 Voice commands no longer hijack real answers

**Before:** every utterance was checked against command patterns, wherever the words appeared:

```python
# voice_agent.py (before)
"stop": [r"\b(stop|wait|pause|hold on|shut up|quiet|cancel)\b"],
"simplify": [r"\b(simplify|simpler|simple|...)\b", ...],
```

An answer like *"I'd **stop** the consumer and **wait** for the queue to drain"* or *"the **simple** fix was an index"* was classified as an interruption, and the answer was thrown away.

**After:** commands are only recognised in **short utterances (7 words or fewer)**, and some must match the whole utterance:

```js
// static/js/interview.js (after)
function detectCommand(text) {
  const t = text.toLowerCase().replace(/[.,!?]/g, "").trim();
  if (t.split(/\s+/).length > 7) return null;          // long = an answer, not a command
  for (const [name, re] of COMMANDS) if (re.test(t)) return name;
  return null;
}
// e.g. ["stop", /^(stop|wait|hold on|pause|quiet|one second)$/]
```

Commands also run **in the browser**, with no server round trip, so "repeat", "hint", "explain it simply", "slow down", "skip" and "next" react instantly.

### 4.3 The interviewer no longer interrupts itself

**Before:** any recognised sound while the interviewer was talking counted as a barge-in:

```js
// static/voice_controller.js (before)
this.recognition.onspeechstart = () => {
    if (this.state === 'speaking') this.handleInstantBargeIn("Voice Activity Detected");
};
```

Without headphones, the microphone hears the interviewer's own voice from the speakers, so it cut itself off mid-question.

**After:** while the interviewer speaks, whatever the mic hears is compared with the sentence being spoken. If most of the words match, it's treated as echo and ignored:

```js
// static/js/interview.js (after)
isEcho(heard) {
  if (!this.speakingText) return false;
  const spoken = new Set(wordsOf(this.speakingText));
  const w = wordsOf(heard);
  const overlap = w.filter((x) => spoken.has(x)).length / w.length;
  return w.length <= 3 ? overlap === 1 : overlap >= 0.6;
}
```

Real speech (two or more words that aren't echo) still stops the interviewer at once, and it becomes the start of your answer.

### 4.4 Layout built for interviewing, not for judges

**Before:** the page included a "Voice Telemetry HUD (Engineering evidence for judges)" with barge-in latency meters and a "Test Real-Time Interruption" button dock. These were useful for a hackathon demo but are noise for a candidate.

**After:** the interview has three clear screens.

1. **Setup:** choose a track card, difficulty, number of questions (3/5/8), interviewer voice (Natural/Browser/Off) and auto-submit. Recent sessions are listed on the side.
2. **Session:** the question in large type, with *Repeat · Explain simpler · Hint · Skip*. Below it, a live transcript with word count and timer, a mic toggle and a "Type instead" fallback. After you submit, a feedback card appears. The sidebar shows session progress and scores.
3. **Summary:** average score, questions answered, time spoken, average answer length, and the main thing to improve on each question.

Keyboard shortcuts: **M** toggles the mic, **Esc** stops the voice, **Ctrl+Enter** submits (or moves to the next question after feedback).

If the mic is blocked or the browser has no speech recognition (Firefox, Safari), the page switches to typing automatically instead of failing.

---

## 5. Speed

| What | Before | After | Effect |
| --- | --- | --- | --- |
| Question audio | Synthesised when each question appeared | All questions for the session prefetched in the background at start | Questions after the first play with no wait |
| "Explain simpler" audio | Server round trip to classify, then synthesise | Simplified text prefetched when the question is shown; command handled in the browser | Near-instant |
| Voice commands | `POST /api/voice/turn` to classify each utterance | Recognised in the browser | No network wait |
| Voice mode | Server TTS only | Natural (server, cached), **Browser** (zero latency), or Off | You choose speed or quality |
| TTS cache | Unbounded dict, grows forever | LRU cache of 300 clips, thread-safe | Fast repeats, bounded memory |
| TTS failure | Played a beep, then browser speech | Server returns 503 and the browser voice takes over directly | No odd chime |

```python
# rime_service.py (before): cache grows without limit
AUDIO_CACHE[cache_key] = result

# tts_service.py (after): bounded, thread-safe LRU
with _lock:
    _cache[key] = audio
    while len(_cache) > CACHE_SIZE:
        _cache.popitem(last=False)
```

`rime_service.py` was renamed to `tts_service.py` because it had already been switched from Rime to Microsoft Edge voices. The old name was misleading.

---

## 6. Question bank and rubrics

### Before

Eleven spoken questions across four topics. Each had a short keyword list:

```python
# voice_agent.py (before)
{
    "id": "b3",
    "question": "Why do you want to join our team specifically?",
    "keywords": ["mission", "product", "growth", "culture", "impact", "engineering"]
}
```

### After

`question_bank.py` has **48 questions in 6 tracks**: Behavioral, Frontend, Backend, System design, Machine learning and Algorithms. Each one carries:

- a **difficulty** (Easy, Medium or Hard; sessions are ordered easy to hard so they warm up)
- a **plain-language version** for "explain it simply"
- a **hint** that nudges without giving the answer away
- a **rubric**: the 4–5 points a strong answer covers, each with phrases that count as covering it
- a **likely follow-up** question

```python
# question_bank.py (after)
_q("be-3", "Medium",
   "Design the API for a payment endpoint so a retried request never charges the customer twice.",
   "How do you make sure retrying a payment request doesn't double-charge someone?",
   "The key idea is idempotency: the client sends a key, the server remembers the result.",
   [("Idempotency key", ["idempotency", "idempotent", "unique key", "request id"]),
    ("Store and return prior result", ["store", "return the same", "cached response", "previous result"]),
    ("Atomic check", ["transaction", "unique constraint", "lock", "atomic"]),
    ("Retries and timeouts", ["retry", "timeout", "network", "backoff"]),
    ("Key expiry", ["expire", "ttl", "24 hours", "cleanup"])]),
```

**Why:** "Why do you want to join our team" doesn't prepare anyone for a real loop. The new questions are the ones that actually come up: isolation levels, idempotent payments, p99 regressions, fan-out-on-write, RAG evaluation, data leakage, Dijkstra with negative edges. The rubric is what makes useful feedback possible (next section).

---

## 7. Answer scoring

### Before

```python
# voice_agent.py (before)
sentiment_polarity = TextBlob(clean_text).sentiment.polarity
confidence_score = max(1, min(10, int((sentiment_polarity + 1) * 5)))
...
overall_score = int((confidence_score * 3) + (clarity_score * 3) + (keyword_coverage * 0.4))
```

Problems:

- **Sentiment isn't confidence.** "The outage was a terrible failure and I fixed it" scores as *less confident* than "it was great".
- "like", "right" and "actually" were counted as fillers, which penalised normal speech ("a cache *like* Redis").
- Feedback was generic ("Try to provide more detail").

### After

`interview_engine.py` scores four things a candidate can act on:

| Part | Weight | What it measures |
| --- | --- | --- |
| **Coverage** | 45% | How many rubric points the answer touched |
| **Structure** | 20% | For stories: situation, *your* action, and result (STAR). For technical answers: trade-offs, examples and reasoning |
| **Depth** | 20% | Roughly 80–260 spoken words is the sweet spot; concrete numbers add a bonus |
| **Delivery** | 15% | Real fillers ("um", "you know", "basically") and hedges ("I guess", "maybe", "not sure") per 100 words |

```python
# interview_engine.py (after)
score = round(0.45 * breakdown["coverage"] + 0.20 * breakdown["structure"]
              + 0.20 * breakdown["depth"] + 0.15 * breakdown["delivery"])
```

The feedback card shows:

- the score and a verdict (*Strong answer*, *Solid, with gaps*, and so on)
- four bars, one per part
- **"What a strong answer covers"**, the rubric with a tick beside each point you hit
- what worked and what to improve, each specific ("Add: idempotency key", "End with the result: what changed, ideally with a number?")
- the likely follow-up question

**Why:** a checklist of missed points is the most useful feedback for interview prep. It tells you exactly what to add next time.

---

## 8. Optional AI feedback

New file: `llm.py`. If `LLM_API_KEY` is set in `.env`, the written feedback and follow-up question come from a language model through any **OpenAI-compatible** API (Groq's free tier, OpenAI, OpenRouter, and so on):

```env
LLM_API_KEY=...
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile
```

- The **numeric score stays rule-based**, so scores stay consistent from session to session.
- The model gets the question, the rubric, and which points the keyword check thinks were missed, so it can catch synonyms the keyword list didn't.
- Any failure (timeout, bad JSON, rate limit) falls back to the rule-based feedback without the user noticing.

**Why:** keyword matching can't understand paraphrases. An LLM can, but the app shouldn't depend on one being configured.

---

## 9. Coding practice (new)

There was no coding practice before. The new page (`/coding`) has three panes: the problem list, the problem statement, and the editor with results.

### Built-in problems (`coding_bank.py`)

There are 18 problems covering the core patterns: hash maps, two pointers, sliding window, stacks and monotonic stacks, binary search, intervals, heaps, BFS/DFS, topological sort and dynamic programming. Each problem has:

- function signatures for **Python and JavaScript**, so starter code is generated automatically
- examples, constraints, two progressive hints, and an "optimal approach" with time and space complexity, hidden until you open it
- **visible and hidden tests**: *Run* checks the examples, *Submit* runs every test
- a comparison mode for answers where order doesn't matter (`unordered`, `unordered_nested`)

Every test case was checked against reference solutions before shipping.

### Where code runs: in the browser, never on the server

```text
JavaScript -> Web Worker (runner-js.worker.js)
Python     -> Web Worker running Pyodide, i.e. CPython compiled to WebAssembly (runner-py.worker.js)
```

```js
// static/js/coding.js (after)
const timer = setTimeout(() => {
  worker.terminate();                       // infinite loop? kill the worker
  finish({ error: `Time limit exceeded (${limit / 1000}s)...` });
}, limit);
```

**Why:** running user code on a Flask server is a security hole (anyone could run `os.system`). Workers keep the code isolated from the page, and terminating a worker cleanly stops infinite loops without freezing the tab.

Other details: CodeMirror editor with syntax highlighting; your code is saved per problem and language; solved problems get a tick; a timer per problem; Ctrl+' runs and Ctrl+Enter submits. If the CodeMirror CDN is blocked, a plain textarea is used instead.

### LeetCode integration (`leetcode_client.py`)

The **"Today's daily problem"** and **"Random problem"** buttons fetch problems from LeetCode's public GraphQL API (random respects the difficulty filter).

- LeetCode's problem HTML is **sanitised on the server**: only formatting tags are allowed, and scripts, event handlers and `javascript:` URLs are removed.
- Paid-only problems are skipped.
- Responses are cached (daily for 1 hour, others for 24 hours).
- LeetCode's test cases aren't public, so for these problems *Run* acts as a scratchpad (your prints show in the Console tab), and a **Submit on LeetCode** button opens the problem there.
- If LeetCode can't be reached, you get a clear message and the built-in problems still work.

---

## 10. Quiz

### Before

Thirty-two recall-level questions with no explanations:

```python
# app.py (before)
{"question": "What does HTML stand for?", "options": ["Hyper Text Markup Language", ...], "answer": 0},
{"question": "Which CSS property changes an element's background color?", ...},
```

### After

`quiz_bank.py` has **60 questions across 6 topics** (JavaScript & the web, Python, Databases & SQL, System design, Algorithms, Machine learning). They're the kind used in screening rounds, several with code snippets:

```python
# quiz_bank.py (after)
_m("What does this log, in order?", ["A C B D", "A D C B", "A C D B", "A B C D"], 2,
   "Synchronous code runs first (A, C). Promise callbacks are microtasks and run before the next task, so D comes before the setTimeout task B.",
   "console.log('A');\nsetTimeout(() => console.log('B'), 0);\nconsole.log('C');\nPromise.resolve().then(() => console.log('D'));"),
```

- The **explanation appears right after you answer**. That's where most of the learning happens.
- Questions and options are shuffled each attempt, so you can't memorise positions.
- Use keys **1–4** to answer and **Enter** to continue.
- The results page lists only the questions you missed, with your answer, the right answer and the explanation. Your best score per topic is remembered.

Trick-question answers were verified by running the code (Python's mutable default argument, JavaScript's event-loop order, `typeof null`).

---

## 11. Resume review

### Before

```python
# app.py (before)
found_skills = [s for s in TECHNICAL_SKILLS if s in text]
```

This is a plain substring match, so "javascript" also counted as "java", "git" matched inside "digital", and "sql" was counted again inside "postgresql". The tone score was again sentiment polarity.

### After

```python
# app.py (after)
def _has_term(text, term):
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None
```

- Skills are matched as whole terms and **grouped the way recruiters scan**: Languages, Frontend, Backend, Data & ML, Infrastructure, Databases.
- **Impact metrics** are detected: `40%`, `10k users`, `3x`, `200 ms`.
- **Passive phrases** like "responsible for", "worked on" and "helped with" are flagged for rewriting.
- The score is weighted toward evidence of impact, not just keyword count.
- Folder import now reads README files first, since they describe the project best.

---

## 12. Backend clean-up

| Issue | Before | After |
| --- | --- | --- |
| Shared state | `TELEMETRY` global dict: every user's interviews mixed together, and lost on restart | Removed. Session state lives in the browser |
| Invalid input crashed the speak API | `float(data.get("speed_alpha"))` raised an error, returning a 500 | Validated, clamped to 0.6–1.5, with friendly error responses |
| Text length | Any length sent to TTS | Capped at 1,200 characters |
| Debug mode | `debug=True` always, including in production | Only when `FLASK_DEBUG=1` |
| Unused code | `/question`, `/analyze`, `/quiz-questions`, `/submit-quiz`, `/api/voice/turn`, `/api/voice/telemetry` | Removed; new routes are grouped under `/api/interview`, `/api/coding`, `/api/quiz` |
| Unused dependency | `textblob` (sentiment) | Removed from `requirements.txt` |
| Committed junk | `.env` and `__pycache__/` were tracked even though `.gitignore` listed them; `*.py[cod` was a broken pattern | Untracked; `.gitignore` fixed |
| Deployment | `web: gunicorn app:app` (one sync worker) | `--workers 2 --threads 4 --timeout 60`, so TTS calls don't block other users |

The login and signup logic (hashed passwords, SQLite/Postgres support, session cookies) was **kept unchanged**. It was already sound.

### API reference (after)

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `/api/interview/session` | `{track, difficulty, count}` → the session's questions |
| POST | `/api/interview/evaluate` | `{question_id, answer, duration_s, track}` → score, breakdown, rubric, feedback |
| POST | `/api/voice/speak` | `{text, speed}` → MP3 (503 if unavailable, so the browser voice takes over) |
| GET | `/api/voice/status` | TTS availability |
| GET | `/api/coding/problems` | Problem list |
| GET | `/api/coding/problems/<id>` | Full problem with tests |
| GET | `/api/coding/leetcode?mode=daily\|random&difficulty=` | A LeetCode problem |
| GET | `/api/quiz/<topic>` | Ten quiz questions with answers and explanations |
| POST | `/extract-resume` | PDF/DOCX → text (unchanged) |
| POST | `/analyze-portfolio` | Resume analysis |

---

## 13. Files added, changed and removed

**Added**

- `templates/base.html`, `templates/_icons.html`, `templates/coding.html`
- `static/css/app.css`
- `static/js/common.js`, `interview.js`, `coding.js`, `runner-js.worker.js`, `runner-py.worker.js`
- `static/img/logo.svg`, `logo-light.svg`
- `question_bank.py`, `interview_engine.py`, `llm.py`, `tts_service.py`, `coding_bank.py`, `leetcode_client.py`, `quiz_bank.py`
- `docs/REDESIGN.md` (this file)

**Rewritten:** `app.py`, `templates/index.html`, `login.html`, `quiz.html`, `portfolio.html`, `README.md`, `.env.example`, `.gitignore`, `Procfile`, `requirements.txt`

**Removed:**

- `static/style.css`, `login.css`, `plexus.js`, `audio_visualizer.js`, `voice_controller.js`, `bg.jpg`, `logo.png`, `minterviewer_logo.svg`
- `voice_agent.py` (replaced by `question_bank.py` and `interview_engine.py`)
- `rime_service.py` (replaced by `tts_service.py`)
- tracked `.env` and `__pycache__/`

---

## 14. Known limits

- **Speech recognition needs Chrome or Edge.** Other browsers get the typing mode.
- **Rubric scoring is keyword-based.** A correct answer in unusual wording can miss a point. Turning on the optional LLM feedback helps with this.
- **LeetCode's API is unofficial.** LeetCode can rate-limit or block server requests. The built-in problems always work.
- **The first Python run downloads Pyodide** (about 10 MB, cached by the browser afterwards). JavaScript runs instantly.
- Session history and solved problems are stored in the browser (`localStorage`), so they don't follow you across devices.
