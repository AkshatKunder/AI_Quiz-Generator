"""Database access for QuizGenius.

Two backends share one small interface (``conn.execute(sql, params)``,
``fetchone``/``fetchall`` returning rows that support ``row["column"]``,
``commit`` and ``close``):

* **SQLite** (default): local development, tests and the Docker image.
* **PostgreSQL**: used when ``DATABASE_URL`` or ``POSTGRES_URL`` is set,
  for serverless hosting such as Vercel, where the filesystem is not
  persistent and every instance would otherwise get its own empty SQLite
  file.

SQL in the app is written with ``?`` placeholders; they are translated to
``%s`` for PostgreSQL.
"""

import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Set either of these to use PostgreSQL (the Vercel/Neon integration sets both).
DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")


def _default_sqlite_path():
    # QUIZ_DB_PATH lets Docker or a demo run keep the database elsewhere
    # (for example on a mounted volume so history survives redeploys).
    if os.getenv("QUIZ_DB_PATH"):
        return os.getenv("QUIZ_DB_PATH")
    if os.getenv("VERCEL"):
        # Vercel's project directory is read-only; /tmp is writable but is
        # wiped and not shared between instances. Only a last resort so the
        # app can boot - configure DATABASE_URL for real use.
        return "/tmp/quiz_app.db"
    return os.path.join(BASE_DIR, "..", "quiz_app.db")


DATABASE = _default_sqlite_path()


def _integrity_errors():
    errors = [sqlite3.IntegrityError]
    try:
        import psycopg

        errors.append(psycopg.IntegrityError)
    except ImportError:
        pass
    return tuple(errors)


#: Catch this to detect duplicate usernames/emails on either backend.
IntegrityError = _integrity_errors()


def using_postgres():
    return bool(DATABASE_URL)


class _PostgresConnection:
    """Wrap a psycopg connection so it behaves like the sqlite3 one we use."""

    def __init__(self, url):
        import psycopg
        from psycopg.rows import dict_row

        self._conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=10)

    def execute(self, sql, params=()):
        return self._conn.execute(sql.replace("?", "%s"), params)

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


def get_db():
    if using_postgres():
        return _PostgresConnection(DATABASE_URL)
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


_SQLITE_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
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
    """,
)

_POSTGRES_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS quiz_attempts (
        id SERIAL PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id),
        topic TEXT NOT NULL,
        difficulty TEXT NOT NULL,
        score INTEGER NOT NULL,
        total_questions INTEGER NOT NULL,
        percentage DOUBLE PRECISION NOT NULL,
        attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        duration_seconds INTEGER NULL
    )
    """,
    "ALTER TABLE quiz_attempts ADD COLUMN IF NOT EXISTS duration_seconds INTEGER NULL",
)

# The quiz a user is currently taking. Kept server-side because a 10-15
# question quiz with explanations is too large for the 4 KB session cookie.
# One row per user: starting a new quiz replaces it.
_ACTIVE_QUIZZES = """
    CREATE TABLE IF NOT EXISTS active_quizzes (
        user_id INTEGER PRIMARY KEY REFERENCES users(id),
        quiz_id TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
"""


def init_db():
    conn = get_db()
    try:
        schema = _POSTGRES_SCHEMA if using_postgres() else _SQLITE_SCHEMA
        for statement in schema:
            conn.execute(statement)
        conn.execute(_ACTIVE_QUIZZES)

        if not using_postgres():
            # Backward-compatible migration: add duration_seconds to
            # pre-existing SQLite databases without recreating data.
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
    finally:
        conn.close()
