from flask import flash, make_response, redirect, render_template, session, url_for
from flask_login import current_user, login_required, login_user

from app.features.auth.repositories import UserRepository
from app.features.twofactor import twofactor_bp
from app.features.twofactor.forms import TwoFactorCodeForm, TwoFactorLoginForm
from app.features.twofactor.services import LOGIN_SESSION_KEY, TwoFactorService

two_factor_service = TwoFactorService()
user_repository = UserRepository()
SETUP_SESSION_KEY = "twofactor_setup"


@twofactor_bp.route("/twofactor", methods=["GET"])
def index():
    return render_template("twofactor/index.html")


@twofactor_bp.app_context_processor
def inject_two_factor_status():
    def two_factor_enabled():
        return current_user.is_authenticated and two_factor_service.is_enabled(current_user)

    return {"two_factor_enabled": two_factor_enabled}


def _pending_secret() -> str:
    pending = session.get(SETUP_SESSION_KEY)
    if pending and pending.get("user_id") == current_user.id:
        return pending["secret"]
    secret = two_factor_service.generate_secret()
    session[SETUP_SESSION_KEY] = {"user_id": current_user.id, "secret": secret}
    return secret


@twofactor_bp.route("/2fa/setup", methods=["GET", "POST"])
@login_required
def setup():
    if two_factor_service.is_enabled(current_user):
        flash("Two-factor authentication is already enabled.", "info")
        return redirect(url_for("profile.edit_profile"))

    secret = _pending_secret()
    form = TwoFactorCodeForm()
    if form.validate_on_submit():
        recovery_codes = two_factor_service.enable(current_user, secret, form.code.data)
        if recovery_codes:
            session.pop(SETUP_SESSION_KEY, None)
            html = render_template("twofactor/setup.html", form=None, recovery_codes=recovery_codes)
            response = make_response(html)
            response.headers["Cache-Control"] = "no-store"
            return response
        flash("That code is not valid. Check your authenticator app and try again.", "danger")

    provisioning_uri = two_factor_service.get_provisioning_uri(current_user, secret)
    return render_template(
        "twofactor/setup.html",
        form=form,
        recovery_codes=None,
        secret=secret,
        qr_base64=two_factor_service.get_qr_code_base64(provisioning_uri),
    )


@twofactor_bp.route("/2fa/disable", methods=["GET", "POST"])
@login_required
def disable():
    if not two_factor_service.is_enabled(current_user):
        flash("Two-factor authentication is not enabled.", "info")
        return redirect(url_for("profile.edit_profile"))

    form = TwoFactorCodeForm()
    if form.validate_on_submit():
        if two_factor_service.disable(current_user, form.code.data):
            flash("Two-factor authentication has been disabled.", "success")
            return redirect(url_for("profile.edit_profile"))
        flash("That code is not valid. Check your authenticator app and try again.", "danger")

    return render_template("twofactor/disable.html", form=form)


@twofactor_bp.route("/2fa/verify", methods=["GET", "POST"])
def verify_login():
    if current_user.is_authenticated:
        return redirect(url_for("public.index"))

    pending = session.get(LOGIN_SESSION_KEY)
    user = user_repository.get_user(pending["user_id"]) if pending else None
    if user is None:
        session.pop(LOGIN_SESSION_KEY, None)
        return redirect(url_for("auth.login"))

    form = TwoFactorLoginForm()
    if form.validate_on_submit():
        if two_factor_service.verify_login_code(user, form.code.data):
            session.pop(LOGIN_SESSION_KEY, None)
            login_user(user, remember=pending.get("remember", False))
            return redirect(url_for("public.index"))
        flash("That code is not valid. Try again or use one of your recovery codes.", "danger")

    return render_template("twofactor/verify.html", form=form)
