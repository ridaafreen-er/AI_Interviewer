import io
import os
import re
import secrets
import sqlite3

from flask import Flask, render_template, request, jsonify, Response, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg
from psycopg.rows import dict_row
from docx import Document
from pypdf import PdfReader
from dotenv import load_dotenv

load_dotenv()  # must run before the modules below read their settings

import coding_bank
import interview_engine
import leetcode_client
import llm
import question_bank
import quiz_bank
import tts_service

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


@app.context_processor
def inject_user():
    name = session.get("user_name") or ""
    return {"user_name": name, "user_initial": (name[:1] or "?").upper()}


# ---------------------------------------------------------------- pages

@app.route("/interview")
@app.route("/studio")
def interview_page():
    return render_template("index.html", active="interview", tracks=question_bank.TRACKS)


@app.route("/coding")
def coding_page():
    return render_template("coding.html", active="coding")


@app.route("/quiz")
def quiz_page():
    return render_template("quiz.html", active="quiz", topics=quiz_bank.TOPICS)


@app.route("/resume")
def resume_page():
    return render_template("portfolio.html", active="resume")


@app.route("/portfolio_page")
def portfolio_page_legacy():
    return redirect(url_for("resume_page"))


# ------------------------------------------------------- interview API

@app.route("/api/interview/session", methods=["POST"])
def interview_session():
    data = request.get_json(silent=True) or {}
    track = data.get("track") if data.get("track") in question_bank.TRACKS else "behavioral"
    difficulty = str(data.get("difficulty", "mixed")).lower()
    try:
        count = min(8, max(1, int(data.get("count", 5))))
    except (TypeError, ValueError):
        count = 5
    questions = question_bank.build_session(track, difficulty, count)
    return jsonify({
        "track": track,
        "track_name": question_bank.TRACKS[track]["name"],
        "questions": [{k: q[k] for k in ("id", "difficulty", "question", "simplified", "hint")} for q in questions],
        "ai_feedback": llm.is_configured(),
    })


@app.route("/api/interview/evaluate", methods=["POST"])
def interview_evaluate():
    data = request.get_json(silent=True) or {}
    question = question_bank.get_question_by_id(str(data.get("question_id", "")))
    if not question:
        return jsonify({"error": "Unknown question."}), 404
    answer = str(data.get("answer", ""))[:8000]
    if not answer.strip():
        return jsonify({"error": "There is no answer to evaluate yet."}), 400
    duration = data.get("duration_s")
    duration = float(duration) if isinstance(duration, (int, float)) else None
    return jsonify(interview_engine.evaluate_answer(question, answer, duration, data.get("track")))


@app.route("/api/voice/status")
def voice_status():
    return jsonify(tts_service.status())


@app.route("/api/voice/speak", methods=["POST"])
def voice_speak():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"error": "No text provided."}), 400
    try:
        speed = float(data.get("speed", 1.0))
    except (TypeError, ValueError):
        speed = 1.0
    try:
        audio, latency_ms, cached = tts_service.synthesize(text, speed)
    except Exception as exc:
        # The browser falls back to its own voice on any non-200 response.
        return jsonify({"error": f"Voice unavailable: {exc}"}), 503
    return Response(audio, mimetype="audio/mpeg", headers={
        "X-TTS-Latency-Ms": str(latency_ms),
        "X-TTS-Cached": "true" if cached else "false",
        "Cache-Control": "private, max-age=3600",
    })


# ---------------------------------------------------------- coding API

@app.route("/api/coding/problems")
def coding_problems():
    return jsonify(coding_bank.list_problems())


@app.route("/api/coding/problems/<problem_id>")
def coding_problem(problem_id):
    problem = coding_bank.get_problem(problem_id)
    if not problem:
        return jsonify({"error": "Problem not found."}), 404
    return jsonify(problem)


@app.route("/api/coding/leetcode")
def coding_leetcode():
    mode = request.args.get("mode", "daily")
    problem = (leetcode_client.daily_problem() if mode == "daily"
               else leetcode_client.random_problem(request.args.get("difficulty")))
    if not problem:
        return jsonify({"error": "LeetCode could not be reached right now. Try a built-in problem instead."}), 502
    return jsonify(problem)


# ------------------------------------------------------------ quiz API

@app.route("/api/quiz/<topic>")
def quiz_questions(topic):
    if topic not in quiz_bank.QUIZZES:
        return jsonify({"error": "Unknown topic."}), 404
    return jsonify({"topic": topic, "name": quiz_bank.TOPICS[topic]["name"], "questions": quiz_bank.QUIZZES[topic]})


# ---------------------------------------------------------- resume API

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


SKILLS = {
    "Languages": ["python", "javascript", "typescript", "java", "c++", "c#", "go", "rust", "kotlin", "swift", "sql", "ruby", "php", "scala"],
    "Frontend": ["react", "next.js", "vue", "angular", "svelte", "html", "css", "tailwind", "redux"],
    "Backend": ["node", "express", "flask", "django", "fastapi", "spring", "graphql", "rest", "grpc"],
    "Data & ML": ["pandas", "numpy", "pytorch", "tensorflow", "scikit-learn", "spark", "llm", "nlp", "machine learning"],
    "Infrastructure": ["aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ci/cd", "linux", "git"],
    "Databases": ["postgresql", "mysql", "mongodb", "redis", "elasticsearch", "dynamodb", "sqlite"],
}
ACTION_VERBS = ["built", "designed", "implemented", "led", "launched", "optimized", "optimised", "reduced",
                "increased", "improved", "automated", "migrated", "shipped", "scaled", "delivered", "owned", "mentored"]
WEAK_PHRASES = ["responsible for", "worked on", "helped with", "involved in", "assisted", "duties included"]


def _has_term(text, term):
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None


@app.route("/analyze-portfolio", methods=["POST"])
def analyze_portfolio():
    data = request.get_json(silent=True) or {}
    raw = str(data.get("portfolio_text", ""))[:300000]
    text = raw.lower()
    if not text.strip():
        return jsonify({"error": "Add some resume or project text first."}), 400

    words = re.findall(r"[a-z0-9+#.]+", text)
    skills = {group: [s for s in terms if _has_term(text, s)] for group, terms in SKILLS.items()}
    skills = {g: s for g, s in skills.items() if s}
    skill_count = sum(len(s) for s in skills.values())
    verbs = [v for v in ACTION_VERBS if _has_term(text, v)]
    weak = [p for p in WEAK_PHRASES if p in text]
    metrics = re.findall(r"\b\d+(?:\.\d+)?\s?(?:%|(?:percent|x|k|m|ms|users|customers|requests)\b)", text)

    skill_score = min(100, skill_count * 9)
    impact_score = min(100, len(verbs) * 12 + len(metrics) * 10 - len(weak) * 8)
    impact_score = max(0, impact_score)
    length_score = 100 if 250 <= len(words) <= 1200 else (60 if len(words) >= 120 else 30)
    score = round(0.4 * skill_score + 0.45 * impact_score + 0.15 * length_score)

    feedback = []
    if len(metrics) < 3:
        feedback.append("Quantify results. Add numbers such as latency saved, users served or percent improved.")
    if weak:
        feedback.append("Replace passive phrases like \"" + weak[0] + "\" with what you built and what changed.")
    if len(verbs) < 4:
        feedback.append("Start bullet points with strong verbs: built, led, reduced, shipped.")
    if skill_count < 5:
        feedback.append("Name the specific tools and technologies you used in each project.")
    if len(words) < 120:
        feedback.append("This is short. Describe two or three projects with your role and the outcome.")
    if not feedback:
        feedback.append("Strong profile. Tailor the top three bullets to each role you apply for.")

    return jsonify({
        "score": score,
        "skills": skills,
        "verbs": verbs,
        "metrics": metrics[:12],
        "weak_phrases": weak,
        "word_count": len(words),
        "feedback": feedback,
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
