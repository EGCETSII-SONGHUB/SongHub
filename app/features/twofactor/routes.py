from flask import render_template

from app.features.twofactor import twofactor_bp


@twofactor_bp.route("/twofactor", methods=["GET"])
def index():
    return render_template("twofactor/index.html")
