"""Routing for the AI-Powered Online Quiz application."""

import json
import time
import uuid

from flask import (
    Blueprint,
    current_app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required

from app.ai import GeminiBusyError, generate_quiz
from app.database import get_db
from app.quiz import (
    DEFAULT_DIFFICULTY,
    DEFAULT_QUESTION_COUNT,
    DIFFICULTIES,
    MAX_TOPIC_LENGTH,
    QUESTION_COUNTS,
    normalize_difficulty,
    normalize_question_count,
)

main = Blueprint("main", __name__)

#: Upper bound for client-reported quiz duration metadata (24 hours).
MAX_DURATION_SECONDS = 24 * 60 * 60


def _format_answer(index, options):
    """Return a human-readable answer label."""
    if index is None or index < 0 or index >= len(options):
        return "No answer selected"
    return options[index]


def _parse_duration_seconds(raw_value):
    """Validate untrusted client-reported duration metadata.

    Returns an int in [0, MAX_DURATION_SECONDS], or None when the
    value is missing/invalid. Never used for scoring.
    """
    if raw_value is None or raw_value == "":
        return None
    try:
        value = int(float(raw_value))
    except (TypeError, ValueError):
        return None
    if value < 0 or value > MAX_DURATION_SECONDS:
        return None
    return value


def _format_duration(total_seconds):
    """Format seconds as MM:SS, or HH:MM:SS after one hour."""
    if total_seconds is None:
        return None
    total_seconds = int(total_seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def _render_home(status=200, **context):
    """Render the quiz setup form with its option lists."""
    context.setdefault("topic", "")
    context.setdefault("difficulty", DEFAULT_DIFFICULTY)
    context.setdefault("question_count", DEFAULT_QUESTION_COUNT)
    return render_template(
        "index.html",
        difficulties=DIFFICULTIES,
        question_counts=QUESTION_COUNTS,
        max_topic_length=MAX_TOPIC_LENGTH,
        **context,
    ), status


@main.route("/")
@login_required
def home():
    """Display the quiz generation form.

    Query parameters (topic, difficulty, count) prefill the form so the
    dashboard and result pages can offer a one-click retry.
    """
    return _render_home(
        topic=request.args.get("topic", "").strip()[:MAX_TOPIC_LENGTH],
        difficulty=normalize_difficulty(request.args.get("difficulty"))
        or DEFAULT_DIFFICULTY,
        question_count=normalize_question_count(request.args.get("count")),
    )


@main.route("/generate", methods=["POST"])
@login_required
def generate():
    """Generate a quiz from the submitted topic, difficulty and length."""
    topic = request.form.get("topic", "").strip()
    raw_difficulty = request.form.get("difficulty", "")
    difficulty = normalize_difficulty(raw_difficulty)
    question_count = normalize_question_count(request.form.get("question_count"))
    form_state = {
        "topic": topic,
        "difficulty": difficulty or DEFAULT_DIFFICULTY,
        "question_count": question_count,
    }

    if not topic:
        return _render_home(
            400,
            error="Topic is required. Please enter a topic and try again.",
            **form_state,
        )

    if len(topic) > MAX_TOPIC_LENGTH:
        return _render_home(
            400,
            error=f"Topic must be {MAX_TOPIC_LENGTH} characters or fewer.",
            **form_state,
        )

    if difficulty is None:
        return _render_home(
            400,
            error="Please choose Easy, Medium or Hard difficulty.",
            **form_state,
        )

    try:
        quiz = generate_quiz(topic, difficulty, question_count)
    except GeminiBusyError:
        current_app.logger.warning("Gemini busy after retries for topic %r", topic)
        return _render_home(
            503,
            error=(
                "Gemini is very busy right now, so we couldn't create your quiz. "
                "Please wait a few seconds and try again."
            ),
            **form_state,
        )
    except Exception:
        # Keep the user-facing message generic, but record the real cause
        # (bad API key, quota, model error) in the server logs.
        current_app.logger.exception("Quiz generation failed for topic %r", topic)
        return _render_home(
            500,
            error=(
                "We were unable to generate the quiz right now. "
                "Please check the Gemini API configuration and try again."
            ),
            **form_state,
        )

    if not quiz:
        return _render_home(
            500,
            error="No questions were generated. Please try again.",
            **form_state,
        )

    quiz_id = uuid.uuid4().hex
    started_at = time.time()
    _save_active_quiz(
        quiz_id,
        {
            "topic": topic,
            "difficulty": difficulty,
            "questions": quiz,
            "question_count": question_count,
            "started_at": started_at,
        },
    )
    # Only the id lives in the signed cookie; the quiz itself is server-side.
    session["quiz_id"] = quiz_id

    return render_template(
        "quiz.html",
        quiz=quiz,
        topic=topic,
        difficulty=difficulty,
        quiz_id=quiz_id,
        quiz_started_at=started_at,
    )


def _save_active_quiz(quiz_id, quiz_data):
    """Store the user's in-progress quiz, replacing any earlier one."""
    conn = get_db()
    try:
        # Delete-then-insert works the same on SQLite and PostgreSQL.
        conn.execute(
            "DELETE FROM active_quizzes WHERE user_id = ?",
            (int(current_user.id),),
        )
        conn.execute(
            "INSERT INTO active_quizzes (user_id, quiz_id, payload) "
            "VALUES (?, ?, ?)",
            (int(current_user.id), quiz_id, json.dumps(quiz_data)),
        )
        conn.commit()
    finally:
        conn.close()


def _pop_active_quiz(quiz_id):
    """Return and delete the user's in-progress quiz if it matches quiz_id.

    Deleting on read means a quiz can be scored only once, even if the
    result form is resubmitted.
    """
    if not quiz_id:
        return None
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT payload FROM active_quizzes WHERE user_id = ? AND quiz_id = ?",
            (int(current_user.id), quiz_id),
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            "DELETE FROM active_quizzes WHERE user_id = ?",
            (int(current_user.id),),
        )
        conn.commit()
    finally:
        conn.close()
    return json.loads(row["payload"])


@main.route("/result", methods=["POST"])
@login_required
def result():
    """Calculate the score, save the attempt, and display the result."""
    quiz_data = _pop_active_quiz(session.pop("quiz_id", None))

    if not quiz_data:
        return redirect(url_for("main.home"))

    questions = quiz_data["questions"]
    score = 0
    results = []

    for index, question in enumerate(questions):
        user_answer = request.form.get(f"question_{index}")

        try:
            user_answer = int(user_answer)
        except (TypeError, ValueError):
            user_answer = None

        if user_answer is not None and not 0 <= user_answer < len(question["options"]):
            user_answer = None

        is_correct = user_answer == question["answer"]
        if is_correct:
            score += 1

        results.append(
            {
                "is_correct": is_correct,
                "answered": user_answer is not None,
                "question": question["question"],
                "options": question["options"],
                "user_answer_text": _format_answer(user_answer, question["options"]),
                "correct_answer_text": question["options"][question["answer"]],
                "explanation": question["explanation"],
            }
        )

    total = len(questions)
    percentage = round(score / total * 100, 1) if total else 0

    # Client-reported stopwatch metadata: informational only, never scored.
    duration_seconds = _parse_duration_seconds(
        request.form.get("duration_seconds")
    )

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO quiz_attempts
                (user_id, topic, difficulty, score,
                 total_questions, percentage, duration_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(current_user.id),
                quiz_data["topic"],
                quiz_data["difficulty"],
                score,
                total,
                percentage,
                duration_seconds,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return render_template(
        "result.html",
        topic=quiz_data["topic"],
        difficulty=quiz_data["difficulty"],
        question_count=quiz_data.get("question_count", total),
        score=score,
        total=total,
        percentage=percentage,
        results=results,
        duration_seconds=duration_seconds,
        duration_display=_format_duration(duration_seconds),
    )


def _topic_breakdown(attempts):
    """Summarise attempts per topic, strongest topics first."""
    topics = {}
    for row in attempts:
        entry = topics.setdefault(
            row["topic"].strip().lower(),
            {"topic": row["topic"], "attempts": 0, "total_pct": 0.0, "best": 0.0},
        )
        entry["attempts"] += 1
        entry["total_pct"] += row["percentage"]
        entry["best"] = max(entry["best"], row["percentage"])

    breakdown = [
        {
            "topic": entry["topic"],
            "attempts": entry["attempts"],
            "average": round(entry["total_pct"] / entry["attempts"], 1),
            "best": entry["best"],
        }
        for entry in topics.values()
    ]
    breakdown.sort(key=lambda item: (-item["average"], -item["attempts"]))
    return breakdown


@main.route("/dashboard")
@login_required
def dashboard():
    """Display quiz history and progress statistics for the logged-in user."""
    conn = get_db()

    try:
        rows = conn.execute(
            """
            SELECT topic, difficulty, score, total_questions,
                   percentage, attempted_at, duration_seconds
            FROM quiz_attempts
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (int(current_user.id),),
        ).fetchall()
    finally:
        conn.close()

    attempts = [
        {**dict(row), "duration_display": _format_duration(row["duration_seconds"])}
        for row in rows
    ]
    total_attempts = len(attempts)
    percentages = [row["percentage"] for row in attempts]

    average_percentage = (
        round(sum(percentages) / total_attempts, 1) if total_attempts else 0
    )
    best_percentage = max(percentages) if percentages else None
    topic_breakdown = _topic_breakdown(attempts)

    # Oldest-to-newest scores of the latest attempts, for the trend chart.
    recent_trend = [
        {
            "percentage": row["percentage"],
            "topic": row["topic"],
            "difficulty": row["difficulty"],
        }
        for row in reversed(attempts[:12])
    ]

    return render_template(
        "dashboard.html",
        attempts=attempts,
        total_attempts=total_attempts,
        average_percentage=average_percentage,
        best_percentage=best_percentage,
        topics_explored=len(topic_breakdown),
        topic_breakdown=topic_breakdown[:6],
        recent_trend=recent_trend,
    )
