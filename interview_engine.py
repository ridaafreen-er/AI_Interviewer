"""
interview_engine.py - Scores a spoken (or typed) interview answer.

The score is built from four parts the candidate can act on:

  Coverage   (45%)  How many rubric points the answer touched.
  Structure  (20%)  STAR signals for stories; trade-offs and examples for technical answers.
  Depth      (20%)  Enough detail, concrete numbers, not rambling.
  Delivery   (15%)  Few filler words and few hedges ("I guess", "maybe").

If an LLM key is configured (see llm.py), the written feedback and a
follow-up question come from the model, and the numeric breakdown stays
rule-based so scores remain consistent between sessions.
"""

import re

import llm

FILLERS = ["um", "uh", "erm", "hmm", "you know", "i mean", "basically", "literally", "sort of", "kind of"]
HEDGES = ["i think", "i guess", "maybe", "probably", "not sure", "i don't know", "i dont know", "perhaps", "i suppose"]

STAR_SIGNALS = {
    "situation": ["when i was", "at my", "we had", "the team", "our team", "the project", "at the time", "last year", "in my"],
    "action": ["i decided", "i built", "i led", "i wrote", "i implemented", "i proposed", "i set up", "i talked", "i worked", "i created", "i started", "so i"],
    "result": ["as a result", "result", "in the end", "ended up", "reduced", "increased", "improved", "saved", "shipped", "launched", "learned"],
}
TECH_SIGNALS = {
    "tradeoff": ["trade-off", "tradeoff", "trade off", "downside", "however", "on the other hand", "it depends", "the cost", "drawback", "versus", "instead"],
    "example": ["for example", "for instance", "such as", "e.g", "like when", "in practice", "in production", "i used"],
    "reasoning": ["because", "so that", "which means", "the reason", "that's why", "therefore"],
}


def _count_phrases(text, phrases):
    counts = {}
    for p in phrases:
        n = len(re.findall(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", text))
        if n:
            counts[p] = n
    return counts


def _contains(text, phrase):
    # Phrases ending in a partial word ("priorit", "memoiz") match prefixes.
    return re.search(r"(?<![a-z])" + re.escape(phrase), text) is not None


def evaluate_answer(question, answer_text, duration_s=None, track=None):
    text = (answer_text or "").strip()
    lower = " " + re.sub(r"\s+", " ", text.lower()) + " "
    words = re.findall(r"[a-zA-Z0-9'%+-]+", text)
    word_count = len(words)

    # 1. Coverage: which rubric points did the answer touch?
    rubric = question.get("rubric", [])
    rubric_result = []
    for point in rubric:
        hit = next((p for p in point["any"] if _contains(lower, p)), None)
        rubric_result.append({"label": point["label"], "covered": bool(hit), "matched": hit})
    covered = sum(1 for r in rubric_result if r["covered"])
    coverage = covered / len(rubric) if rubric else 0.6

    # 2. Structure
    is_story = (track or "").startswith("beh") or question.get("id", "").startswith("beh")
    signals = STAR_SIGNALS if is_story else TECH_SIGNALS
    present = {k: any(_contains(lower, p) for p in v) for k, v in signals.items()}
    structure = sum(present.values()) / len(present)

    # 3. Depth: aim for roughly 80-260 spoken words, reward concrete numbers.
    has_numbers = bool(re.search(r"\d", text)) or bool(re.search(r"\b(percent|twice|half|double|thousand|million)\b", lower))
    if word_count < 25:
        depth = 0.15
    elif word_count < 60:
        depth = 0.5
    elif word_count <= 260:
        depth = 0.9
    else:
        depth = 0.7  # long answers lose focus
    if has_numbers:
        depth = min(1.0, depth + 0.1)

    # 4. Delivery: fillers and hedges per 100 words
    filler_counts = _count_phrases(lower, FILLERS)
    hedge_counts = _count_phrases(lower, HEDGES)
    per100 = 100 / max(word_count, 1)
    filler_rate = sum(filler_counts.values()) * per100
    hedge_rate = sum(hedge_counts.values()) * per100
    delivery = max(0.0, 1.0 - filler_rate * 0.08 - hedge_rate * 0.1)

    breakdown = {
        "coverage": round(coverage * 100),
        "structure": round(structure * 100),
        "depth": round(depth * 100),
        "delivery": round(delivery * 100),
    }
    score = round(0.45 * breakdown["coverage"] + 0.20 * breakdown["structure"]
                  + 0.20 * breakdown["depth"] + 0.15 * breakdown["delivery"])
    if word_count < 8:
        score = min(score, 15)

    # Written feedback
    strengths, improvements = [], []
    hits = [r["label"] for r in rubric_result if r["covered"]]
    misses = [r["label"] for r in rubric_result if not r["covered"]]
    if hits:
        strengths.append("Covered: " + ", ".join(h.lower() for h in hits[:3]) + ".")
    if is_story and present.get("result"):
        strengths.append("You closed the story with an outcome, which is what interviewers remember.")
    if not is_story and present.get("tradeoff"):
        strengths.append("You discussed trade-offs instead of giving a one-sided answer.")
    if has_numbers:
        strengths.append("Concrete numbers made the answer more believable.")

    if misses:
        improvements.append("Add: " + misses[0].lower() + (". Also consider " + misses[1].lower() if len(misses) > 1 else "") + ".")
    if is_story and not present.get("result"):
        improvements.append("End with the result. What changed, ideally with a number?")
    if is_story and not present.get("action"):
        improvements.append("Say \"I\" more than \"we\". Make your own actions clear.")
    if not is_story and not present.get("tradeoff"):
        improvements.append("Mention at least one trade-off or downside of your approach.")
    if word_count < 60:
        improvements.append("Go deeper. Aim for about a minute with one specific example.")
    elif word_count > 260:
        improvements.append("Tighten it. Lead with the main point, then support it.")
    if filler_rate > 3:
        top = max(filler_counts, key=filler_counts.get)
        improvements.append(f"Replace \"{top}\" with a short pause.")
    if hedge_rate > 2:
        improvements.append("Fewer hedges like \"I think\" or \"maybe\". State your view, then qualify it once.")

    if score >= 80:
        verdict = "Strong answer"
    elif score >= 60:
        verdict = "Solid, with gaps"
    elif score >= 40:
        verdict = "Partial answer"
    else:
        verdict = "Needs more work"

    spoken = f"{verdict}. You covered {covered} of {len(rubric)} key points."
    if misses:
        spoken += f" To make it stronger, talk about {misses[0].lower()}."

    result = {
        "score": score,
        "verdict": verdict,
        "breakdown": breakdown,
        "rubric": rubric_result,
        "strengths": strengths[:3],
        "improvements": improvements[:3],
        "followup": question.get("followup", ""),
        "word_count": word_count,
        "duration_s": duration_s,
        "fillers": filler_counts,
        "hedges": hedge_counts,
        "spoken_summary": spoken,
        "source": "rules",
    }

    # Optional: richer written feedback from an LLM
    ai = llm.review_answer(question, text, result) if word_count >= 8 else None
    if ai:
        result["strengths"] = ai.get("strengths") or result["strengths"]
        result["improvements"] = ai.get("improvements") or result["improvements"]
        result["followup"] = ai.get("followup") or result["followup"]
        if ai.get("spoken_summary"):
            result["spoken_summary"] = ai["spoken_summary"]
        result["source"] = "ai"
    return result
