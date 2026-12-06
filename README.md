# lockinterview

*Lock in before the real one.*

A voice-first mock interview app. The interviewer asks real questions out loud, listens to your spoken answer, and scores it against a rubric of what strong answers cover. It also includes coding practice with tests that run in your browser, technical quizzes, and a resume review.

## What's inside

| Page | What it does |
| --- | --- |
| **Interview** | Six tracks (Behavioral, Frontend, Backend, System design, Machine learning, Algorithms) with 48 questions. Speak or type your answer. You can talk over the interviewer, and voice commands like "repeat", "hint", "explain it simply", "skip" and "I'm done" work hands-free. Each answer is scored on coverage, structure, depth and delivery, with a checklist of what you hit and missed. |
| **Coding** | 18 classic interview problems with hidden tests, in Python (via Pyodide) or JavaScript. Code runs in a Web Worker in your browser, never on the server. You can also pull LeetCode's daily or a random problem. |
| **Quiz** | 60 screening-level questions across six topics. Each one gets an explanation right after you answer. |
| **Resume** | Upload a PDF, DOCX or project folder. You see the skills detected, impact metrics, action verbs and passive phrases worth rewriting. |

## Quick start

```bash
git clone https://github.com/ridaafreen-er/AI_Interviewer.git
cd AI_Interviewer
pip install -r requirements.txt
cp .env.example .env        # optional: every setting has a default
python app.py
```

Open http://localhost:8080 in Chrome or Edge. Speech recognition needs one of those browsers, and headphones stop the interviewer from hearing itself.

## Configuration (`.env`)

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Keeps people signed in across restarts. Set this in production. |
| `EDGE_TTS_VOICE` | Interviewer voice, for example `en-US-AriaNeural` or `en-IN-NeerjaNeural`. Free, no key needed. |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | Optional AI-written feedback and follow-up questions through any OpenAI-compatible API. Groq has a free tier. |
| `DATABASE_URL` | Postgres in production. Without it, a local SQLite file is used. |

## Project structure

```text
app.py               Flask routes: auth, pages and JSON APIs
question_bank.py     Interview questions and rubrics, by track
interview_engine.py  Scores an answer: coverage, structure, depth, delivery
llm.py               Optional AI feedback (OpenAI-compatible API)
tts_service.py       Interviewer voice via edge-tts, with an LRU cache
coding_bank.py       Coding problems, signatures and test cases
leetcode_client.py   LeetCode daily/random problems, HTML sanitised
quiz_bank.py         Quiz questions with explanations
templates/           base.html layout plus one template per page
static/css/app.css   The design system: palette, type, components
static/js/           interview.js, coding.js, runner workers, common.js
docs/REDESIGN.md     What changed in the redesign, and why
```

## Deploying

The `Procfile` runs gunicorn with 2 workers and 4 threads. On Render or Railway, set `SECRET_KEY` and `DATABASE_URL`.

## License

MIT. Created by [Rida Aafreen](https://github.com/ridaafreen-er).
