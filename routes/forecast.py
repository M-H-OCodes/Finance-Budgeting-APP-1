"""End-of-month forecast (SC7) and savings suggestions (SC11)."""
from flask import Blueprint, g, render_template

from routes.context import forecast_bundle
from routes.helpers import login_required, today

bp = Blueprint("forecast", __name__, url_prefix="/forecast")


@bp.route("/")
@login_required
def index():
    bundle = forecast_bundle(g.user, today())
    return render_template("forecast/index.html", **bundle)
