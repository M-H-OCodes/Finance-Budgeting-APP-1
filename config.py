"""Application settings.

Secrets and paths are read from environment variables so that the same
code runs on a laptop and on the HTTPS host without editing files.
"""
import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    """Default settings used by create_app()."""

    # Signs the session cookie. MUST be set to a long random value in
    # production (see README). The fallback is only for local development.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-not-secret-change-me")

    DATABASE = os.environ.get(
        "DATABASE", os.path.join(BASE_DIR, "instance", "kifaro.sqlite3")
    )

    # Session cookie hardening.
    SESSION_COOKIE_HTTPONLY = True          # JavaScript cannot read the cookie
    SESSION_COOKIE_SAMESITE = "Lax"         # not sent on cross-site POSTs
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE") == "1"  # HTTPS only
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)

    # CSRF tokens last for the whole session (an installed app can stay
    # open for hours, and an expired token would lose the user's form).
    WTF_CSRF_TIME_LIMIT = None

    # Pakistan Standard Time is UTC+5 all year (no daylight saving), so a
    # fixed offset is exact and needs no time-zone database. The server
    # itself may run on UTC, so "today" must be worked out from this.
    APP_UTC_OFFSET_HOURS = int(os.environ.get("APP_UTC_OFFSET_HOURS", "5"))

    # Bump when CSS/JS change so browsers fetch fresh copies.
    ASSET_VERSION = "4"
