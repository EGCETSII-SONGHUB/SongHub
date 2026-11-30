from flask import jsonify, render_template
from flask_login import login_required

from app.features.auth.decorators import role_required
from app.features.auth.models import Role
from app.features.zenodo import zenodo_bp
from app.features.zenodo.services import ZenodoService


@zenodo_bp.route("/zenodo", methods=["GET"])
def index():
    return render_template("zenodo/index.html")


@zenodo_bp.route("/zenodo/status", methods=["GET"])
@login_required
def zenodo_status():
    return jsonify({"success": ZenodoService().test_connection()})


@zenodo_bp.route("/zenodo/test", methods=["GET"])
@role_required(Role.ADMIN)
def zenodo_test() -> dict:
    service = ZenodoService()
    return service.test_full_connection()
