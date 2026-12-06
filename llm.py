"""
llm.py - Optional AI feedback through any OpenAI-compatible chat API.

Nothing here is required. With no key set, the app uses rule-based
feedback only. To turn it on, set in .env:

    LLM_API_KEY=...                                  # e.g. a free Groq key
    LLM_BASE_URL=https://api.groq.com/openai/v1      # or https://api.openai.com/v1, OpenRouter, ...
    LLM_MODEL=llama-3.3-70b-versatile                # any chat model the provider offers
"""

import json
import os

import requests

API_KEY = os.getenv("LLM_API_KEY", "").strip()
BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "12"))


def is_configured():
    return bool(API_KEY)


SYSTEM_PROMPT = (
    "You are a senior interviewer giving concise, specific feedback on a candidate's spoken answer. "
    "The answer is a speech-to-text transcript, so ignore transcription errors and punctuation. "
    "Reply with JSON only, using this shape: "
    '{"strengths": [string, ...], "improvements": [string, ...], "followup": string, "spoken_summary": string}. '
    "Give at most 2 strengths and 3 improvements, each one sentence and specific to what the candidate said. "
    "followup is one natural follow-up question an interviewer would ask next. "
    "spoken_summary is two short sentences the interviewer says aloud, warm but honest."
)


def review_answer(question, answer, rule_result):
    if not API_KEY:
        return None
    missed = [r["label"] for r in rule_result["rubric"] if not r["covered"]]
    user_msg = (
        f"Question: {question['question']}\n"
        f"Key points a strong answer covers: {', '.join(r['label'] for r in question.get('rubric', []))}\n"
        f"Points the keyword check thinks were missed: {', '.join(missed) or 'none'}\n"
        f"Candidate answer:\n{answer[:4000]}"
    )
    try:
        resp = requests.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={
                "model": MODEL,
                "temperature": 0.3,
                "max_tokens": 450,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            },
            timeout=TIMEOUT_S,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content[content.find("{"): content.rfind("}") + 1])
        return {
            "strengths": [str(s) for s in data.get("strengths", [])][:2],
            "improvements": [str(s) for s in data.get("improvements", [])][:3],
            "followup": str(data.get("followup", ""))[:300],
            "spoken_summary": str(data.get("spoken_summary", ""))[:400],
        }
    except Exception as exc:  # network error, bad JSON, rate limit: fall back to rules
        print(f"[llm] feedback unavailable: {exc}")
        return None
