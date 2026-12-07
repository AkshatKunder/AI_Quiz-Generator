"""Quiz constants and validation helpers shared by routes and templates."""

DIFFICULTIES = ("Easy", "Medium", "Hard")
DEFAULT_DIFFICULTY = "Easy"

QUESTION_COUNTS = (5, 10, 15)
DEFAULT_QUESTION_COUNT = 5

MAX_TOPIC_LENGTH = 120


def normalize_difficulty(raw_value):
    """Return a supported difficulty, or None when the value is unknown."""
    value = (raw_value or "").strip().capitalize()
    return value if value in DIFFICULTIES else None


def normalize_question_count(raw_value):
    """Return a supported question count, falling back to the default."""
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return DEFAULT_QUESTION_COUNT
    return value if value in QUESTION_COUNTS else DEFAULT_QUESTION_COUNT
