"""Flask application for the AI-Powered Online Quiz."""

import os

from flask import Flask
from dotenv import load_dotenv
from flask_login import LoginManager

from app.database import init_db

load_dotenv()

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

app = Flask(
    __name__,
    template_folder=os.path.join(_PROJECT_ROOT, "templates"),
    static_folder=os.path.join(_PROJECT_ROOT, "static"),
)

# `or` (not a getenv default) so an empty FLASK_SECRET_KEY, e.g. one saved
# blank in a hosting dashboard, also falls back instead of disabling sessions.
app.secret_key = (
    os.getenv("FLASK_SECRET_KEY", "").strip() or "dev-secret-key-local-use-only"
)

if os.getenv("VERCEL"):
    from werkzeug.middleware.proxy_fix import ProxyFix

    # Vercel terminates HTTPS in front of the app; trust its forwarded
    # headers so redirects and generated URLs use https and the real host.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.update(
        SESSION_COOKIE_SECURE=True,
        REMEMBER_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if app.secret_key == "dev-secret-key-local-use-only":
        app.logger.warning(
            "FLASK_SECRET_KEY is not set: sessions use an insecure default key."
        )

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.init_app(app)


def register_routes():
    """Register application routes."""
    from app.routes import main as routes_blueprint
    from app.auth import auth as auth_blueprint

    app.register_blueprint(routes_blueprint)
    app.register_blueprint(auth_blueprint)


register_routes()
init_db()
