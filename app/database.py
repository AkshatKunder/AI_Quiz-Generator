import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# QUIZ_DB_PATH lets Docker or a demo run keep the database elsewhere
# (for example on a mounted volume so history survives redeploys).
DATABASE = os.getenv("QUIZ_DB_PATH") or os.path.join(BASE_DIR, "..", "quiz_app.db")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            percentage REAL NOT NULL,
            attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # The quiz a user is currently taking. Kept server-side because a
    # 10-15 question quiz with explanations is too large for the 4 KB
    # session cookie. One row per user: starting a new quiz replaces it.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS active_quizzes (
            user_id INTEGER PRIMARY KEY,
            quiz_id TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Backward-compatible migration: add duration_seconds to
    # pre-existing databases without recreating data.
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(quiz_attempts)").fetchall()
    }
    if "duration_seconds" not in columns:
        conn.execute(
            "ALTER TABLE quiz_attempts "
            "ADD COLUMN duration_seconds INTEGER NULL"
        )

    conn.commit()
    conn.close()
