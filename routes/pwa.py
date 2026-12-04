"""Files that make Kifaro an installable Progressive Web App.

The service worker must be served from the site ROOT (/sw.js), not from
/static/, because a service worker can only control pages at or below its
own URL. Serving it from / lets it control the whole app.
"""
from flask import Blueprint, current_app, render_template, send_from_directory

bp = Blueprint("pwa", __name__)


@bp.route("/sw.js")
def service_worker():
    response = send_from_directory(current_app.static_folder, "sw.js",
                                   mimetype="application/javascript")
    # Always check for a new version, so updates reach installed apps.
    response.headers["Cache-Control"] = "no-cache"
    return response


@bp.route("/manifest.webmanifest")
def manifest():
    response = send_from_directory(current_app.static_folder, "manifest.webmanifest",
                                   mimetype="application/manifest+json")
    response.headers["Cache-Control"] = "no-cache"
    return response


@bp.route("/favicon.ico")
def favicon():
    """Some browsers ask for /favicon.ico directly, whatever the page says."""
    return send_from_directory(current_app.static_folder, "icons/icon-192.png",
                               mimetype="image/png")


@bp.route("/offline")
def offline():
    """Shown by the service worker when there is no internet connection.
    It contains no personal data, so it is safe to cache."""
    response = current_app.make_response(render_template("offline.html"))
    response.headers["Cache-Control"] = "public, max-age=0"
    return response


@bp.route("/install")
def install_help():
    """Step-by-step install instructions for every device (iPhone has no
    install prompt, so it needs these steps)."""
    return render_template("install_help.html")
