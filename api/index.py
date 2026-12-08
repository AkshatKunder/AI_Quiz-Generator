"""Vercel serverless entry point: exposes the Flask app as `app`."""

import os
import sys

# Make the project root importable so `app` (the package) resolves.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402,F401
