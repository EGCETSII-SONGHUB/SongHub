import logging
import os

from flask import Flask
from flask_login import LoginManager
from splent_framework.assets.asset_registry import register_asset
from splent_framework.blueprints.base_blueprint import BaseBlueprint

auth_bp = BaseBlueprint("auth", __name__, template_folder="templates")
logger = logging.getLogger(__name__)


def init_feature(app: Flask) -> None:
    """Configure Flask-Login when the auth feature is registered.

    Lives here (not in app/__init__.py) so the central app factory stays
    feature-agnostic — login is an auth concern, not a product concern.
    """
    register_asset("js", "auth.assets", subfolder="js", filename="scripts.js")

    from app.features.auth.forms import ResendVerificationForm
    from app.features.auth.seeders import ensure_default_users

    default_users_seeded = False

    @app.before_request
    def seed_default_users_in_production():
        nonlocal default_users_seeded
        if default_users_seeded or app.testing:
            return
        if os.getenv("FLASK_ENV") != "production":
            return
        if os.getenv("SEED_DEFAULT_USERS", "true").lower() not in {"1", "true", "yes"}:
            default_users_seeded = True
            return
        default_users_seeded = True
        try:
            ensure_default_users()
        except Exception as exc:
            logger.warning("Could not ensure default users: %s", exc)

    @app.context_processor
    def inject_resend_verification_form():
        return {"resend_verification_form": ResendVerificationForm()}

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    @login_manager.user_loader
    def load_user(user_id):
        from app.features.auth.models import User

        return User.query.get(int(user_id))
