"""HTTP integration tests for the twofactor feature.

Drive the application through the Flask test client. The ``test_client``
fixture from splent_framework rebuilds a clean DB per test for full isolation.
"""

import re
import secrets

import pyotp
import pytest

pytestmark = pytest.mark.integration


def test_twofactor_index_responds(test_client):
    response = test_client.get("/twofactor")
    assert response.status_code == 200, "/twofactor did not return 200"


# --- Helpers --------------------------------------------------------------

EMAIL = "login2fa@example.com"
PASSWORD = secrets.token_urlsafe(12)


def _signup(test_client):
    test_client.post(
        "/signup/",
        data={"email": EMAIL, "password": PASSWORD, "name": "Two", "surname": "Factor"},
        follow_redirects=False,
    )


def _enable_2fa(test_client):
    """Activa la 2FA desde el perfil y devuelve (secreto, códigos de recuperación)."""
    test_client.get("/2fa/setup")
    with test_client.session_transaction() as flask_session:
        secret = flask_session["twofactor_setup"]["secret"]
    response = test_client.post("/2fa/setup", data={"code": pyotp.TOTP(secret).now()})
    assert response.status_code == 200
    assert b"Save your recovery codes" in response.data
    codes = re.findall(rb"<li>([0-9a-f]{5}-[0-9a-f]{5})</li>", response.data)
    return secret, [code.decode() for code in codes]


def _wrong_code(secret):
    return "000000" if pyotp.TOTP(secret).now() != "000000" else "111111"


def _login_with_password(test_client, remember=False):
    data = {"email": EMAIL, "password": PASSWORD}
    if remember:
        data["remember_me"] = "y"
    return test_client.post("/login", data=data, follow_redirects=False)


def _is_logged_in(test_client):
    return test_client.get("/profile/edit", follow_redirects=False).status_code == 200


# --- Activación -----------------------------------------------------------


def test_setup_page_shows_qr_without_error(test_client):
    _signup(test_client)
    response = test_client.get("/2fa/setup")
    assert response.status_code == 200
    assert b"data:image/png;base64," in response.data
    assert b"That code is not valid" not in response.data


def test_setup_with_invalid_code_shows_error(test_client):
    _signup(test_client)
    test_client.get("/2fa/setup")
    with test_client.session_transaction() as flask_session:
        secret = flask_session["twofactor_setup"]["secret"]
    response = test_client.post("/2fa/setup", data={"code": _wrong_code(secret)})
    assert b"That code is not valid" in response.data


def test_setup_with_valid_code_enables_2fa(test_client):
    _signup(test_client)
    _, codes = _enable_2fa(test_client)
    assert len(codes) == 10
    assert b"Disable 2FA" in test_client.get("/profile/edit").data


# --- Login ------------------------------------------------------------------


def test_login_without_2fa_does_not_ask_code(test_client):
    _signup(test_client)
    test_client.get("/logout")
    response = _login_with_password(test_client)
    assert response.status_code == 302
    assert "/2fa/verify" not in response.headers["Location"]
    assert _is_logged_in(test_client)


def test_login_with_2fa_asks_code_after_password(test_client):
    _signup(test_client)
    _enable_2fa(test_client)
    test_client.get("/logout")

    response = _login_with_password(test_client)

    assert response.status_code == 302
    assert "/2fa/verify" in response.headers["Location"]
    assert not _is_logged_in(test_client)


def test_login_with_valid_totp_logs_in(test_client):
    _signup(test_client)
    secret, _ = _enable_2fa(test_client)
    test_client.get("/logout")
    _login_with_password(test_client)

    response = test_client.post("/2fa/verify", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=False)

    assert response.status_code == 302
    assert _is_logged_in(test_client)


def test_login_with_invalid_totp_is_rejected(test_client):
    _signup(test_client)
    secret, _ = _enable_2fa(test_client)
    test_client.get("/logout")
    _login_with_password(test_client)

    response = test_client.post("/2fa/verify", data={"code": _wrong_code(secret)})

    assert b"That code is not valid" in response.data
    assert not _is_logged_in(test_client)


def test_verify_page_without_password_step_redirects_to_login(test_client):
    response = test_client.get("/2fa/verify", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_with_remember_me_sets_remember_cookie(test_client):
    _signup(test_client)
    secret, _ = _enable_2fa(test_client)
    test_client.get("/logout")
    _login_with_password(test_client, remember=True)

    response = test_client.post("/2fa/verify", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=False)

    assert "remember_token=" in " ".join(response.headers.getlist("Set-Cookie"))


# --- Recuperación -----------------------------------------------------------


def test_login_with_recovery_code_works_only_once(test_client):
    _signup(test_client)
    _, codes = _enable_2fa(test_client)
    test_client.get("/logout")

    _login_with_password(test_client)
    test_client.post("/2fa/verify", data={"code": codes[0]})
    assert _is_logged_in(test_client)

    test_client.get("/logout")
    _login_with_password(test_client)
    response = test_client.post("/2fa/verify", data={"code": codes[0]})
    assert b"That code is not valid" in response.data
    assert not _is_logged_in(test_client)


# --- Desactivación ----------------------------------------------------------


def test_disable_with_invalid_code_keeps_2fa(test_client):
    _signup(test_client)
    secret, _ = _enable_2fa(test_client)

    response = test_client.post("/2fa/disable", data={"code": _wrong_code(secret)})

    assert b"That code is not valid" in response.data
    assert b"Disable 2FA" in test_client.get("/profile/edit").data


def test_disable_with_valid_code_turns_off_2fa(test_client):
    _signup(test_client)
    secret, _ = _enable_2fa(test_client)

    response = test_client.post("/2fa/disable", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=True)

    assert b"Two-factor authentication has been disabled." in response.data
    test_client.get("/logout")
    login = _login_with_password(test_client)
    assert "/2fa/verify" not in login.headers["Location"]
