import os
import time
import random
import urllib.parse
import io
import sqlite3
import secrets
from functools import wraps
from flask import Flask, render_template, request, jsonify, Response, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg
from psycopg.rows import dict_row
from docx import Document
from pypdf import PdfReader
from textblob import TextBlob
from dotenv import load_dotenv
import rime_service
import voice_agent

load_dotenv()

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("RENDER") == "true",
)
DATABASE_URL = os.environ.get("DATABASE_URL", "").replace("postgres://", "postgresql://", 1)
DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "users.db"))


def open_user_database():
    if DATABASE_URL:
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    os.makedirs(os.path.dirname(os.path.abspath(DATABASE_PATH)), exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_user_database():
    connection = open_user_database()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.commit()
    finally:
        connection.close()


def get_user_by_email(email):
    connection = open_user_database()
    try:
        marker = "%s" if DATABASE_URL else "?"
        return connection.execute(
            f"SELECT email, full_name, password_hash FROM users WHERE email = {marker}",
            (email,),
        ).fetchone()
    finally:
        connection.close()


initialize_user_database()


@app.before_request
def enforce_account_login():
    allowed_endpoints = {"home", "login", "signup", "logout", "static"}
    if request.endpoint is None or request.endpoint in allowed_endpoints:
        return None
    if session.get("user_email"):
        return None
    if request.path.startswith("/api/") or request.method != "GET":
        return jsonify({"error": "Please sign in to use this feature."}), 401
    return redirect(url_for("home"))



# Telemetry session state for Hackathon Voice & Interruption Benchmarking
TELEMETRY = {
    "total_turns": 0,
    "total_interruptions": 0,
    "interruption_types": {},
    "barge_in_latencies": [],
    "total_filler_words": 0,
    "questions_asked": 0
}

print("AI Interviewer app is starting...")

# Interview Question Bank
QUESTIONS = ["Why do you want to work for our company?",
	"Where do you see yourself in 5 years?",
	"How do you handle stress or pressure?",
	"What motivates you?",
	"Are you a team player or do you prefer working alone?",
	"Do you have any questions for us?",
    "Tell me about yourself.",
    "What are your strengths?",
    "What is your biggest weakness?",
    "Why should we hire you?",
    "Describe a challenging situation you handled."
]

QUIZ_QUESTIONS = [
    {
        "id": 1,
        "question": "How many technical projects do you have in your portfolio?",
        "options": [
            {"text": "0", "score": 0},
            {"text": "1-2", "score": 10},
            {"text": "3-5", "score": 20},
            {"text": "5+", "score": 25}
        ]
    },
    {
        "id": 2,
        "question": "What is the status of your resume?",
        "options": [
            {"text": "Not started", "score": 0},
            {"text": "In progress", "score": 10},
            {"text": "Completed & reviewed", "score": 25}
        ]
    },
    {
        "id": 3,
        "question": "How confident are you with technical coding questions?",
        "options": [
            {"text": "Not confident", "score": 5},
            {"text": "Somewhat confident", "score": 15},
            {"text": "Very confident", "score": 25}
        ]
    },
    {
        "id": 4,
        "question": "How would you rate your communication skills?",
        "options": [
            {"text": "Need improvement", "score": 5},
            {"text": "Good", "score": 15},
            {"text": "Excellent", "score": 25}
        ]
    },
    {
        "id": 5,
        "question": "How many mock interviews have you practiced?",
        "options": [
            {"text": "None", "score": 0},
            {"text": "1-2", "score": 15},
            {"text": "5+", "score": 25}
        ]
    },
    {
        "id": 6,
        "question": "Do you have a live portfolio or GitHub link ready?",
        "options": [
            {"text": "No", "score": 0},
            {"text": "Yes, but needs work", "score": 10},
            {"text": "Yes, it's polished", "score": 25}
        ]
    }
]

TECHNICAL_QUESTIONS = {
    "web": [
        {"question": "What does HTML stand for?", "options": ["Hyper Text Markup Language", "High Tech Modern Language", "Hyperlink and Text Markup Language"], "answer": 0},
        {"question": "Which CSS property changes an element's background color?", "options": ["color", "background-color", "bgcolor"], "answer": 1},
        {"question": "What does JavaScript's map() method return?", "options": ["A new array with transformed items", "The first matching item", "A sorted version of the original array"], "answer": 0},
        {"question": "Which HTML element is intended for a page's main content?", "options": ["<main>", "<section>", "<content>", "<body-main>"], "answer": 0},
        {"question": "What does CSS Grid primarily help create?", "options": ["Two-dimensional layouts", "Database tables", "Animations only", "Server routes"], "answer": 0},
        {"question": "What does event.preventDefault() do?", "options": ["Stops the browser's default action", "Removes an event listener", "Stops all JavaScript", "Reloads the page"], "answer": 0},
        {"question": "Which attribute provides alternative text for an image?", "options": ["title", "alt", "caption", "label"], "answer": 1},
        {"question": "What does a semantic HTML element provide?", "options": ["Meaning about the content's role", "Automatic database access", "A CSS animation", "Encrypted page content"], "answer": 0}
    ],
    "backend": [
        {"question": "What is the primary purpose of a database index?", "options": ["To encrypt data", "To speed up data retrieval", "To reduce storage space"], "answer": 1},
        {"question": "Which HTTP method is most appropriate for creating a resource?", "options": ["GET", "PUT", "POST"], "answer": 2},
        {"question": "What does ACID stand for in database transactions?", "options": ["Atomicity, Consistency, Isolation, Durability", "Accuracy, Complexity, Integrity, Design", "Access, Control, Identification, Distribution"], "answer": 0},
        {"question": "What does a database transaction help ensure?", "options": ["A group of operations succeeds or fails as a unit", "Every query is cached", "Tables have no indexes", "Data is always public"], "answer": 0},
        {"question": "Which HTTP status code usually means a resource was not found?", "options": ["201", "301", "404", "503"], "answer": 2},
        {"question": "What is the purpose of a database migration?", "options": ["Version and apply schema changes", "Compress database backups", "Encrypt every query", "Create UI components"], "answer": 0},
        {"question": "What is a common benefit of a connection pool?", "options": ["Reuses database connections", "Stores passwords in source code", "Replaces SQL", "Prevents all network failures"], "answer": 0},
        {"question": "Which practice helps prevent SQL injection?", "options": ["Build SQL with string concatenation", "Use parameterized queries", "Disable database indexes", "Trust all user input"], "answer": 1}
    ],
    "api": [
        {"question": "What does REST stand for?", "options": ["Representational State Transfer", "Remote Extension Service Tool", "Resource Exchange Standard Template"], "answer": 0},
        {"question": "Which HTTP status code represents successful resource creation?", "options": ["200 OK", "201 Created", "204 No Content"], "answer": 1},
        {"question": "What is the main format used in modern Web APIs?", "options": ["XML", "CSV", "JSON"], "answer": 2},
        {"question": "What does an HTTP 401 response generally indicate?", "options": ["Authentication is required or invalid", "The server moved permanently", "The request succeeded", "The resource was created"], "answer": 0},
        {"question": "Which HTTP method is generally safe and intended to retrieve data?", "options": ["POST", "PATCH", "GET", "DELETE"], "answer": 2},
        {"question": "What is pagination used for in an API?", "options": ["Splitting large result sets into smaller pages", "Encrypting response bodies", "Validating passwords", "Changing HTTP methods"], "answer": 0},
        {"question": "What does an idempotent operation mean?", "options": ["Repeating it has the same intended effect as doing it once", "It always returns an empty response", "It can only be called once", "It never changes server state"], "answer": 0},
        {"question": "Which header commonly tells a server the request body is JSON?", "options": ["Accept-Language", "Content-Type", "Cache-Control", "Location"], "answer": 1}
    ],
    "ai_ds_ml": [
        {"question": "What is supervised learning?", "options": ["Learning without labeled data", "Learning with labeled data", "Learning through trial and error"], "answer": 1},
        {"question": "Which Python library is commonly used for DataFrames?", "options": ["NumPy", "Pandas", "Scikit-Learn"], "answer": 1},
        {"question": "What is the purpose of an activation function in a neural network?", "options": ["To initialize weights", "To introduce non-linearity", "To normalize every input"], "answer": 1},
        {"question": "What is a validation set mainly used for?", "options": ["Tuning model choices during development", "Replacing all training data", "Encrypting model weights", "Measuring network latency"], "answer": 0},
        {"question": "What does a classification model predict?", "options": ["A category or class", "Only a continuous number", "A database schema", "A source-code patch"], "answer": 0},
        {"question": "Why are features often scaled before training?", "options": ["To put numeric inputs on comparable ranges", "To remove all labels", "To increase the number of classes", "To guarantee perfect accuracy"], "answer": 0},
        {"question": "What does precision measure?", "options": ["The share of predicted positives that are truly positive", "The share of negatives correctly rejected", "Average training time", "Number of model parameters"], "answer": 0},
        {"question": "What is data leakage in machine learning?", "options": ["Unavailable future information influences training or evaluation", "A model uses too few layers", "A dataset is stored as CSV", "Training runs on a GPU"], "answer": 0}
    ]
}

FILLER_WORDS = ["um", "uh", "like", "actually", "basically", "you know"]

@app.route("/")
def home():
    if session.get("user_email"):
        return redirect(url_for("interview_page"))
    return render_template("login.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if session.get("user_email"):
            return redirect(url_for("interview_page"))
        return render_template("login.html")

    data = request.get_json(silent=True) or request.form
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not email or not password:
        return jsonify({"error": "Enter your email and password."}), 400

    user = get_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "The email or password is incorrect."}), 401

    session.clear()
    session["user_email"] = user["email"]
    session["user_name"] = user["full_name"]
    return jsonify({"success": True})


@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or request.form
    full_name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if len(full_name) < 2:
        return jsonify({"error": "Enter your name to create an account."}), 400
    if len(full_name) > 100:
        return jsonify({"error": "Name must be 100 characters or fewer."}), 400
    email_domain = email.rsplit("@", 1)[-1]
    if email.count("@") != 1 or not email_domain or "." not in email_domain:
        return jsonify({"error": "Enter a valid email address."}), 400
    if len(password) < 8:
        return jsonify({"error": "Choose a password with at least 8 characters."}), 400
    if len(password) > 256:
        return jsonify({"error": "Password must be 256 characters or fewer."}), 400
    if get_user_by_email(email):
        return jsonify({"error": "An account with that email already exists. Sign in instead."}), 409

    connection = open_user_database()
    try:
        marker = "%s" if DATABASE_URL else "?"
        connection.execute(
            f"INSERT INTO users (email, full_name, password_hash) VALUES ({marker}, {marker}, {marker})",
            (email, full_name, generate_password_hash(password)),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        if get_user_by_email(email):
            return jsonify({"error": "An account with that email already exists. Sign in instead."}), 409
        raise
    finally:
        connection.close()

    session.clear()
    session["user_email"] = email
    session["user_name"] = full_name
    return jsonify({"success": True})


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/interview")
@app.route("/studio")
def interview_page():
    return render_template("index.html")

@app.route("/quiz")
def quiz_page():
    return render_template("quiz.html")

@app.route("/portfolio_page")
def portfolio_page():
    return render_template("portfolio.html")

@app.route("/technical-questions/<topic>")
def get_technical_questions(topic):
    questions = TECHNICAL_QUESTIONS.get(topic, [])
    return jsonify(questions)

@app.route("/submit-technical-quiz", methods=["POST"])
def submit_technical_quiz():
    data = request.get_json()
    user_answers = data.get("answers", [])
    topic = data.get("topic")
    
    questions = TECHNICAL_QUESTIONS.get(topic, [])
    correct_count = 0
    
    for i, ans in enumerate(user_answers):
        if i < len(questions) and ans == questions[i]["answer"]:
            correct_count += 1
            
    score = int((correct_count / len(questions)) * 100) if questions else 0
    
    level = "Beginner"
    if score >= 80: level = "Advanced"
    elif score >= 50: level = "Intermediate"
    
    return jsonify({
        "score": score,
        "level": level,
        "correct": correct_count,
        "total": len(questions)
    })

@app.route("/quiz-questions")
def get_quiz_questions():
    return jsonify(QUIZ_QUESTIONS)

@app.route("/submit-quiz", methods=["POST"])
def submit_quiz():
    data = request.get_json()
    answers = data.get("answers", [])
    
    total_score = sum(answers)
    max_possible = len(QUIZ_QUESTIONS) * 25 
    percentage = (total_score / max_possible) * 100
    
    level = "Beginner"
    if percentage >= 80:
        level = "Ready"
    elif percentage >= 50:
        level = "Intermediate"
        
    tips = []
    if percentage < 80:
        tips.append("Consider building more projects for your portfolio.")
    if percentage < 60:
        tips.append("Focus on improving your technical fundamentals.")
    if percentage < 40:
        tips.append("Refine your resume and practice basic communication.")
        
    return jsonify({
        "score": int(percentage),
        "level": level,
        "tips": tips
    })

# Send random interview question
@app.route("/question")
def get_question():
    return jsonify({
        "question": random.choice(QUESTIONS)
    })

# Analyze answer
@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    answer = data.get("answer", "").lower()

    words = answer.split()
    filler_count = sum(words.count(w) for w in FILLER_WORDS)

    sentiment = TextBlob(answer).sentiment.polarity
    confidence = max(1, min(10, int((sentiment + 1) * 5)))
    clarity = max(1, 10 - filler_count)

    feedback = []

    if filler_count > 3:
        feedback.append("Reduce filler words to sound more confident.")

    if confidence < 5:
        feedback.append("Use more positive and assertive language.")

    if len(words) < 20:
        feedback.append("Answer is too short. Try adding examples or details.")

    return jsonify({
        "confidence": confidence,
        "clarity": clarity,
        "filler_words": filler_count,
        "feedback": feedback
    })

TECHNICAL_SKILLS = ["python", "javascript", "html", "css", "sql", "git", "react", "node", "flask", "django", "aws", "docker", "kubernetes", "java", "c++", "ruby", "php", "typescript", "mongodb", "postgresql"]
IMPACT_WORDS = ["developed", "implemented", "designed", "managed", "led", "optimized", "increased", "reduced", "solved", "created", "built", "delivered"]

@app.route("/extract-resume", methods=["POST"])
def extract_resume():
    uploaded = request.files.get("resume")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Choose a PDF or DOCX resume to upload."}), 400

    extension = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
    if extension not in {"pdf", "docx"}:
        return jsonify({"error": "Upload a PDF or Word document (.docx)."}), 400

    raw_file = uploaded.read(10 * 1024 * 1024 + 1)
    if len(raw_file) > 10 * 1024 * 1024:
        return jsonify({"error": "The file is too large. Maximum size is 10 MB."}), 413

    try:
        if extension == "pdf":
            pdf = PdfReader(io.BytesIO(raw_file))
            if pdf.is_encrypted:
                return jsonify({"error": "This PDF is password-protected. Please upload an unlocked copy."}), 400
            pages = pdf.pages[:100]
            extracted_text = "\n".join(page.extract_text() or "" for page in pages)
        else:
            document = Document(io.BytesIO(raw_file))
            parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        parts.append(row_text)
            extracted_text = "\n".join(parts)
    except Exception:
        return jsonify({"error": "This file could not be read. Please check that it is a valid PDF or DOCX document."}), 400

    extracted_text = extracted_text.strip()[:300000]
    if not extracted_text:
        return jsonify({"error": "No selectable text was found. Scanned PDFs need OCR before upload."}), 400

    return jsonify({"filename": uploaded.filename, "text": extracted_text})


@app.route("/analyze-portfolio", methods=["POST"])
def analyze_portfolio():
    data = request.get_json()
    text = data.get("portfolio_text", "").lower()
    
    if not text.strip():
        return jsonify({"error": "Please provide some text to analyze."}), 400

    words = text.split()
    
    # 1. Skill Analysis
    found_skills = [s for s in TECHNICAL_SKILLS if s in text]
    skill_score = min(10, len(found_skills) * 2)
    
    # 2. Impact Analysis
    found_impacts = [w for w in IMPACT_WORDS if w in text]
    impact_score = min(10, len(found_impacts) * 1.5)
    
    # 3. Tone Analysis
    sentiment = TextBlob(text).sentiment.polarity
    tone_score = max(1, min(10, int((sentiment + 1) * 5)))
    
    # 4. Overall Score
    overall_score = int((skill_score + impact_score + tone_score) / 3 * 10)
    
    feedback = []
    if len(found_skills) < 3:
        feedback.append("Try to highlight more specific technical skills.")
    if len(found_impacts) < 3:
        feedback.append("Use more action verbs like 'Optimized' or 'Delivered' to show impact.")
    if tone_score < 5:
        feedback.append("Your tone seems a bit passive. Try using more assertive and positive language.")
    if len(words) < 50:
        feedback.append("Your portfolio description is a bit short. Add more details about your projects.")

    return jsonify({
        "score": overall_score,
        "skills": found_skills,
        "impacts": found_impacts,
        "tone": tone_score,
        "feedback": feedback
    })

# ==========================================
# VOICE-NATIVE RIME & INTERRUPTION API
# ==========================================

@app.route("/api/voice/status", methods=["GET"])
def voice_status():
    """Return Rime service status and telemetry health."""
    status = rime_service.get_rime_status()
    status["telemetry"] = {
        "total_interruptions": TELEMETRY["total_interruptions"],
        "total_turns": TELEMETRY["total_turns"],
        "avg_barge_in_latency_ms": (
            round(sum(TELEMETRY["barge_in_latencies"]) / len(TELEMETRY["barge_in_latencies"]), 1)
            if TELEMETRY["barge_in_latencies"] else 0
        )
    }
    return jsonify(status)

@app.route("/api/voice/question", methods=["GET"])
def voice_question():
    """Fetch next interview question with simplified version and hints."""
    topic = request.args.get("topic", "behavioral")
    q = voice_agent.get_question(topic)
    TELEMETRY["questions_asked"] += 1
    return jsonify({
        "question": q,
        "topic": topic
    })

@app.route("/api/voice/speak", methods=["POST"])
def voice_speak():
    """
    Synthesizes speech using Rime's Mist API.
    Streams audio bytes directly back to browser with performance headers.
    """
    data = request.get_json() or {}
    text = data.get("text", "").strip()
    speaker = data.get("speaker")
    model_id = data.get("model_id")
    speed_alpha = float(data.get("speed_alpha", 1.0))

    if not text:
        return jsonify({"error": "No text provided"}), 400

    try:
        synth = rime_service.synthesize_speech(
            text=text,
            speaker=speaker,
            model_id=model_id,
            speed_alpha=speed_alpha
        )

        headers = {
            "Content-Type": synth["content_type"],
            "X-Rime-Latency-Ms": str(synth["latency_ms"]),
            "X-Rime-Source": synth["source"],
            "X-Rime-Cached": "true" if synth.get("cached") else "false",
            "X-Rime-Speaker": synth.get("speaker", "astra"),
            "X-Rime-Model": synth.get("model", "mistv2")
        }
        
        # If fallback simulation, include text so browser Web Speech can optionally articulate
        if synth["source"] == "simulation_fallback":
            headers["X-Rime-Fallback-Text"] = urllib.parse.quote(synth.get("fallback_text", ""))

        return Response(synth["audio_bytes"], mimetype=synth["content_type"], headers=headers)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/voice/turn", methods=["POST"])
def voice_turn():
    """
    Core Full-Duplex Conversational Turn Handler.
    Differentiates between:
    1. Mid-speech Interruptions / Barge-ins ("Stop, explain that simpler")
    2. Spoken candidate answers ("I implemented indexing using B-Trees...")
    """
    data = request.get_json() or {}
    user_input = data.get("user_input", "").strip()
    current_q = data.get("current_question", {})
    topic = data.get("topic", "behavioral")
    is_barge_in = data.get("is_barge_in", False)
    barge_in_latency_ms = data.get("barge_in_latency_ms", None)

    TELEMETRY["total_turns"] += 1

    # Check for interruption
    detected = voice_agent.detect_interruption(user_input)
    is_interruption = is_barge_in or detected["is_interruption"]

    if is_interruption:
        TELEMETRY["total_interruptions"] += 1
        int_type = detected["type"] or "stop"
        TELEMETRY["interruption_types"][int_type] = TELEMETRY["interruption_types"].get(int_type, 0) + 1
        
        if barge_in_latency_ms is not None and barge_in_latency_ms > 0:
            TELEMETRY["barge_in_latencies"].append(float(barge_in_latency_ms))

        # Generate context-aware recovery response
        recovery = voice_agent.handle_interruption_recovery(int_type, current_q)

        return jsonify({
            "mode": "interruption_recovery",
            "interruption_type": int_type,
            "barge_in_latency_ms": barge_in_latency_ms,
            "recovery_title": recovery["recovery_title"],
            "spoken_script": recovery["spoken_script"],
            "new_question": recovery["new_question"],
            "speed_alpha": recovery.get("speed_alpha", 1.0)
        })

    # Normal Candidate Answer Evaluation
    eval_result = voice_agent.evaluate_spoken_answer(user_input, current_q)
    TELEMETRY["total_filler_words"] += eval_result["total_fillers"]

    return jsonify({
        "mode": "answer_evaluation",
        "evaluation": eval_result,
        "spoken_script": eval_result["spoken_summary"]
    })

@app.route("/api/voice/telemetry", methods=["GET"])
def voice_telemetry():
    """Returns real-time engineering telemetry for hackathon judges."""
    latencies = TELEMETRY["barge_in_latencies"]
    avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else 0
    min_latency = round(min(latencies), 1) if latencies else 0
    max_latency = round(max(latencies), 1) if latencies else 0

    return jsonify({
        "total_turns": TELEMETRY["total_turns"],
        "total_interruptions": TELEMETRY["total_interruptions"],
        "interruption_types": TELEMETRY["interruption_types"],
        "barge_in_metrics": {
            "avg_cutoff_ms": avg_latency,
            "min_cutoff_ms": min_latency,
            "max_cutoff_ms": max_latency,
            "sample_count": len(latencies)
        },
        "total_filler_words": TELEMETRY["total_filler_words"],
        "questions_asked": TELEMETRY["questions_asked"]
    })

@app.route("/api/voice/reset-metrics", methods=["POST"])
def voice_reset_metrics():
    """Reset telemetry metrics for a clean demo recording run."""
    global TELEMETRY
    TELEMETRY = {
        "total_turns": 0,
        "total_interruptions": 0,
        "interruption_types": {},
        "barge_in_latencies": [],
        "total_filler_words": 0,
        "questions_asked": 0
    }
    return jsonify({"success": True, "message": "Telemetry reset successfully"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=True)
