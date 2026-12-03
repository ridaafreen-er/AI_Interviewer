"""
voice_agent.py - Conversational Voice Agent & Interruption Recovery Engine

Manages:
1. Barge-In Interruption Classification (Simplification, Clarification, Pacing, Hints, Aborts)
2. Context-Aware Recovery Generation (ELI5 simplifying, repeating, hints, pacing changes)
3. Spoken Answer Evaluation (Filler words, sentiment, technical keywords, verbal fluency)
4. Multi-Topic Interview Trajectory & Telemetry tracking
"""

import re
import random
from textblob import TextBlob

# Expanded filler words for conversational voice evaluation
FILLER_WORDS = [
    "um", "uh", "like", "actually", "basically", "you know", 
    "i mean", "sort of", "kind of", "right", "honestly"
]

INTERVIEW_TOPICS = {
    "behavioral": [
        {
            "id": "b1",
            "question": "Tell me about yourself and what drives your passion for software engineering.",
            "simplified": "In simple terms: who are you, and why do you love coding?",
            "hint": "Focus on 3 points: your background, a recent project you loved, and where you want to grow.",
            "keywords": ["passion", "project", "experience", "team", "learn", "problem"]
        },
        {
            "id": "b2",
            "question": "Describe a challenging technical situation you handled and how you resolved it under pressure.",
            "simplified": "Tell me about a tough bug or outage you fixed when the stakes were high.",
            "hint": "Use the STAR method: Situation, Task, Action, and Result.",
            "keywords": ["debug", "incident", "solved", "team", "fixed", "collaborate", "learned"]
        },
        {
            "id": "b3",
            "question": "Why do you want to join our team specifically?",
            "simplified": "What makes you excited about this specific role compared to other companies?",
            "hint": "Connect our product vision to your own career goals.",
            "keywords": ["mission", "product", "growth", "culture", "impact", "engineering"]
        },
        {
            "id": "b4",
            "question": "How do you handle disagreements with teammates on code architecture or tech stack choices?",
            "simplified": "What do you do when another engineer disagrees with your code design?",
            "hint": "Talk about empathy, data-driven decisions, code reviews, and finding consensus.",
            "keywords": ["listen", "compromise", "architecture", "data", "review", "respect"]
        }
    ],
    "backend": [
        {
            "id": "be1",
            "question": "How does database indexing work under the hood, and what are the trade-offs of having too many indexes?",
            "simplified": "Think of a book's index. Why do indexes make reads faster, but writes slower?",
            "hint": "Think about B-trees, fast lookups on SELECT queries, versus disk writes on INSERT and UPDATE.",
            "keywords": ["b-tree", "lookup", "write", "read", "disk", "overhead", "query", "insert"]
        },
        {
            "id": "be2",
            "question": "Explain ACID properties in transactional databases and why Isolation is particularly challenging in distributed systems.",
            "simplified": "What does ACID stand for, and why is it tough when multiple users update data at the exact same moment?",
            "hint": "Atomicity, Consistency, Isolation, Durability. Mention race conditions and locking.",
            "keywords": ["atomicity", "consistency", "isolation", "durability", "transaction", "lock", "concurrency"]
        },
        {
            "id": "be3",
            "question": "What strategies would you use to handle a sudden 10x traffic surge on an API service?",
            "simplified": "If ten times more users suddenly hit your website, how do you keep the servers from crashing?",
            "hint": "Think about caching with Redis, horizontal scaling, load balancers, and rate limiting.",
            "keywords": ["cache", "redis", "load balancer", "horizontal", "scale", "rate limit", "queue"]
        }
    ],
    "web": [
        {
            "id": "fe1",
            "question": "Explain the JavaScript Event Loop, the microtask queue, and how asynchronous callbacks are scheduled.",
            "simplified": "How does JavaScript do multiple tasks at once when it only has a single main thread?",
            "hint": "Think about call stack, web APIs, the microtask queue (promises), and macrotask queue (setTimeout).",
            "keywords": ["call stack", "microtask", "queue", "promise", "event loop", "single thread", "async"]
        },
        {
            "id": "fe2",
            "question": "How do you optimize Core Web Vitals, specifically Largest Contentful Paint and Cumulative Layout Shift?",
            "simplified": "How do you make a webpage load lightning fast and stop elements from jumping around as it renders?",
            "hint": "Mention image compression, CDN caching, reserving aspect-ratio boxes, and critical CSS.",
            "keywords": ["lcp", "cls", "image", "cdn", "css", "render", "performance", "cache"]
        }
    ],
    "ai_ds_ml": [
        {
            "id": "ai1",
            "question": "How do you prevent overfitting in deep learning models, and what role do regularization and dropout play?",
            "simplified": "How do you stop an AI from memorizing training data like flashcards instead of genuinely learning patterns?",
            "hint": "Mention dropout layers, L1/L2 regularization, early stopping, and data augmentation.",
            "keywords": ["overfitting", "dropout", "regularization", "generalize", "validation", "weights", "early stopping"]
        },
        {
            "id": "ai2",
            "question": "Explain the Transformer attention mechanism and why self-attention revolutionized natural language processing.",
            "simplified": "How does an AI model figure out which words in a sentence relate to each other?",
            "hint": "Mention Query, Key, Value vectors, parallel processing versus RNNs, and positional encoding.",
            "keywords": ["query", "key", "value", "self-attention", "parallel", "transformer", "tokens"]
        }
    ]
}

# Regex patterns to detect interruption intent
INTERRUPTION_PATTERNS = {
    "simplify": [
        r"\b(simplify|simpler|simple|explain.*simple|layman|eli5|plain english|too complex|too hard|confusing)\b",
        r"\b(what does that mean|i don['’]t understand|break it down|easier)\b"
    ],
    "repeat": [
        r"\b(repeat|say again|come again|once more|didn['’]t hear|pardon|what was the question)\b"
    ],
    "hint": [
        r"\b(hint|clue|help me|i['’]m stuck|give me a tip|where do i start)\b"
    ],
    "slow_down": [
        r"\b(slow down|too fast|speak slower|slowly)\b"
    ],
    "stop": [
        r"\b(stop|wait|pause|hold on|shut up|quiet|cancel)\b"
    ],
    "skip": [
        r"\b(skip|next question|change question|change topic|move on|different question)\b"
    ]
}

def detect_interruption(text: str) -> dict:
    """
    Analyzes spoken user input to determine if it is an interruption command.
    Returns:
    {
        "is_interruption": bool,
        "type": "simplify" | "repeat" | "hint" | "slow_down" | "stop" | "skip" | None,
        "confidence": float,
        "matched_phrase": str
    }
    """
    clean = text.lower().strip()
    if not clean:
        return {"is_interruption": False, "type": None, "confidence": 0.0, "matched_phrase": ""}

    for intent, regex_list in INTERRUPTION_PATTERNS.items():
        for pattern in regex_list:
            match = re.search(pattern, clean, re.IGNORECASE)
            if match:
                return {
                    "is_interruption": True,
                    "type": intent,
                    "confidence": 0.95,
                    "matched_phrase": match.group(0)
                }

    # Short commands checking
    if clean in ["stop", "wait", "hold on", "pause", "no wait"]:
        return {"is_interruption": True, "type": "stop", "confidence": 0.99, "matched_phrase": clean}

    return {"is_interruption": False, "type": None, "confidence": 0.0, "matched_phrase": ""}

def get_question(topic: str = "behavioral", question_id: str = None) -> dict:
    """Fetch an interview question from the bank."""
    topic_questions = INTERVIEW_TOPICS.get(topic, INTERVIEW_TOPICS["behavioral"])
    if question_id:
        for q in topic_questions:
            if q["id"] == question_id:
                return q
    return random.choice(topic_questions)

def handle_interruption_recovery(interruption_type: str, current_question: dict) -> dict:
    """
    Generates an immediate, natural recovery response based on the interruption type.
    """
    if not current_question:
        current_question = get_question("behavioral")

    spoken_script = ""
    recovery_title = ""

    if interruption_type == "simplify":
        recovery_title = "Simplified Explanation (ELI5)"
        spoken_script = (
            f"No problem! Let's break it down simply. "
            f"{current_question.get('simplified', current_question['question'])} "
            f"Take your time and give it your best shot."
        )
    elif interruption_type == "repeat":
        recovery_title = "Question Replayed"
        spoken_script = (
            f"Sure thing, let me repeat that: "
            f"{current_question['question']}"
        )
    elif interruption_type == "hint":
        recovery_title = "Helpful Guidance Provided"
        spoken_script = (
            f"Here is a helpful clue: {current_question.get('hint', 'Focus on your personal experience and real examples.')} "
            f"How would you approach it with that in mind?"
        )
    elif interruption_type == "slow_down":
        recovery_title = "Pacing Adjusted"
        spoken_script = (
            f"Understood. I will slow down for you. "
            f"{current_question['question']} Whenever you are ready."
        )
    elif interruption_type == "skip":
        new_q = get_question()
        recovery_title = "Next Question"
        spoken_script = (
            f"Understood, let's pivot to another question. "
            f"{new_q['question']}"
        )
        return {
            "recovery_title": recovery_title,
            "spoken_script": spoken_script,
            "new_question": new_q,
            "speed_alpha": 1.0
        }
    elif interruption_type == "stop":
        recovery_title = "Playback Halted"
        spoken_script = "I've stopped. Let me know when you'd like me to continue or if you'd like another question."
    else:
        recovery_title = "Clarification"
        spoken_script = f"Got it. {current_question['question']}"

    return {
        "recovery_title": recovery_title,
        "spoken_script": spoken_script,
        "new_question": current_question,
        "speed_alpha": 0.85 if interruption_type == "slow_down" else 1.0
    }

def evaluate_spoken_answer(answer_text: str, question: dict) -> dict:
    """
    Analyzes the candidate's spoken response:
    - Counts filler words
    - Assesses technical keyword coverage
    - Calculates clarity and confidence
    - Produces constructive feedback for Rime to speak aloud
    """
    clean_text = answer_text.strip()
    words = clean_text.lower().split()
    total_word_count = len(words)

    # 1. Filler words count
    filler_counts = {}
    total_fillers = 0
    lower_text = clean_text.lower()
    for filler in FILLER_WORDS:
        # Match whole word/phrase
        count = len(re.findall(r'\b' + re.escape(filler) + r'\b', lower_text))
        if count > 0:
            filler_counts[filler] = count
            total_fillers += count

    # 2. Sentiment and Confidence
    sentiment_polarity = TextBlob(clean_text).sentiment.polarity
    confidence_score = max(1, min(10, int((sentiment_polarity + 1) * 5)))
    
    # 3. Clarity & Fluency
    fluency_deduction = min(6, total_fillers * 1.5)
    clarity_score = max(1, min(10, int(10 - fluency_deduction)))

    # 4. Keyword relevance
    matched_keywords = []
    expected_keywords = question.get("keywords", [])
    for kw in expected_keywords:
        if kw in lower_text:
            matched_keywords.append(kw)

    keyword_coverage = int((len(matched_keywords) / max(1, len(expected_keywords))) * 100) if expected_keywords else 80

    # 5. Verbal Feedback Generation
    feedback_points = []
    spoken_feedback_list = []

    if total_fillers > 2:
        top_filler = max(filler_counts, key=filler_counts.get)
        feedback_points.append(f"Noticed {total_fillers} filler words, especially '{top_filler}'. Try pausing silently instead.")
        spoken_feedback_list.append(f"Try to minimize filler words like '{top_filler}'.")

    if total_word_count < 15:
        feedback_points.append("Your answer was quite brief. Elaborate with concrete examples or metrics.")
        spoken_feedback_list.append("Try to provide more detail and real-world examples in your response.")
    elif total_word_count > 120:
        feedback_points.append("Great depth, but make sure to keep your key takeaway crisp and concise.")

    if keyword_coverage >= 60:
        feedback_points.append(f"Strong technical articulation! Covered key concepts: {', '.join(matched_keywords)}.")
        spoken_feedback_list.append("Excellent technical articulation and relevant vocabulary.")
    elif expected_keywords and keyword_coverage < 30:
        feedback_points.append(f"Tip: Mention core concepts like {', '.join(expected_keywords[:3])} to demonstrate mastery.")

    overall_score = int((confidence_score * 3) + (clarity_score * 3) + (keyword_coverage * 0.4))
    overall_score = max(10, min(100, overall_score))

    spoken_critique = " ".join(spoken_feedback_list) if spoken_feedback_list else "Strong, confident answer. Well articulated!"
    followup_prompt = f"Thanks for that answer. {spoken_critique} Ready for the next question?"

    return {
        "overall_score": overall_score,
        "confidence_score": confidence_score,
        "clarity_score": clarity_score,
        "word_count": total_word_count,
        "total_fillers": total_fillers,
        "filler_breakdown": filler_counts,
        "matched_keywords": matched_keywords,
        "keyword_coverage": keyword_coverage,
        "feedback_points": feedback_points,
        "spoken_summary": followup_prompt
    }
