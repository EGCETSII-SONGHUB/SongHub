"""Service-level tests for the twofactor feature.

These exercise services and repositories against a real database, without
going through the HTTP layer. Use the ``test_app`` fixture (provides an app
context + reset DB) from splent_framework.
"""

import secrets

import pyotp
import pytest

from app import db
from app.features.auth.models import User
from app.features.twofactor.models import RecoveryCode
from app.features.twofactor.services import RECOVERY_CODES_COUNT, TwoFactorService

pytestmark = pytest.mark.service


@pytest.fixture
def user(test_app, clean_database):
    user = User(email="service2fa@example.com", password=secrets.token_urlsafe(12))
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def service(test_app):
    with test_app.app_context():
        yield TwoFactorService()


def _enable(service, user):
    secret = service.generate_secret()
    codes = service.enable(user, secret, pyotp.TOTP(secret).now())
    return secret, codes


def _wrong_code(secret):
    current = pyotp.TOTP(secret).now()
    return "000000" if current != "000000" else "111111"


# --- Activación ---------------------------------------------------------


def test_enable_with_valid_first_code(service, user):
    secret, codes = _enable(service, user)
    assert service.is_enabled(user) is True
    assert len(codes) == RECOVERY_CODES_COUNT


def test_enable_with_invalid_first_code(service, user):
    secret = service.generate_secret()
    assert service.enable(user, secret, _wrong_code(secret)) is None
    assert service.is_enabled(user) is False


def test_provisioning_uri_contains_email_and_issuer(service, user):
    uri = service.get_provisioning_uri(user, service.generate_secret())
    assert uri.startswith("otpauth://totp/")
    assert "service2fa%40example.com" in uri and "issuer=SongHub" in uri


# --- Login con código ------------------------------------------------------


def test_login_code_valid(service, user):
    secret, _ = _enable(service, user)
    assert service.verify_login_code(user, pyotp.TOTP(secret).now()) is True


def test_login_code_invalid(service, user):
    secret, _ = _enable(service, user)
    assert service.verify_login_code(user, _wrong_code(secret)) is False


def test_login_code_rejected_when_2fa_disabled(service, user):
    assert service.verify_login_code(user, "123456") is False


# --- Códigos de recuperación -----------------------------------------------


def test_recovery_codes_are_stored_hashed(service, user):
    _, codes = _enable(service, user)
    stored = [rc.code_hash for rc in RecoveryCode.query.filter_by(user_id=user.id).all()]
    assert len(stored) == RECOVERY_CODES_COUNT
    assert not set(codes) & set(stored)


def test_recovery_code_works_once(service, user):
    _, codes = _enable(service, user)
    assert service.verify_login_code(user, codes[0]) is True
    assert service.verify_login_code(user, codes[0]) is False
    assert service.verify_login_code(user, codes[1]) is True


def test_unknown_recovery_code_is_rejected(service, user):
    _enable(service, user)
    assert service.use_recovery_code(user, "aaaaa-bbbbb") is False


def test_generate_recovery_codes_invalidates_old_ones(service, user):
    _, old_codes = _enable(service, user)
    service.generate_recovery_codes(user)
    assert service.use_recovery_code(user, old_codes[0]) is False


# --- Desactivación ---------------------------------------------------------


def test_disable_with_valid_current_code(service, user):
    secret, _ = _enable(service, user)
    assert service.disable(user, pyotp.TOTP(secret).now()) is True
    assert service.is_enabled(user) is False
    assert RecoveryCode.query.filter_by(user_id=user.id).count() == 0


def test_disable_with_invalid_code(service, user):
    secret, _ = _enable(service, user)
    assert service.disable(user, _wrong_code(secret)) is False
    assert service.is_enabled(user) is True
