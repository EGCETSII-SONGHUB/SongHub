"""Repository-level tests for the twofactor feature.

These exercise the repository in isolation against a real database — no
service orchestration, no HTTP. Use the ``test_app`` fixture from
splent_framework for the app context and a fresh DB.
"""

import secrets
from datetime import datetime, timezone

import pyotp
import pytest

from app import db
from app.features.auth.models import User
from app.features.twofactor.repositories import RecoveryCodeRepository, TwoFactorConfigRepository

pytestmark = pytest.mark.repository


@pytest.fixture
def user(test_app, clean_database):
    user = User(email="repo2fa@example.com", password=secrets.token_urlsafe(12))
    db.session.add(user)
    db.session.commit()
    return user


def test_get_by_user_id_returns_config(user):
    repository = TwoFactorConfigRepository()
    secret = pyotp.random_base32()
    repository.create(user_id=user.id, secret=secret, enabled=True)
    assert repository.get_by_user_id(user.id).secret == secret


def test_get_by_user_id_returns_none_without_config(user):
    assert TwoFactorConfigRepository().get_by_user_id(user.id) is None


def test_get_unused_ignores_used_codes(user):
    repository = RecoveryCodeRepository()
    repository.create(user_id=user.id, code_hash="a")
    repository.create(user_id=user.id, code_hash="b", used_at=datetime.now(timezone.utc))
    assert [code.code_hash for code in repository.get_unused_by_user_id(user.id)] == ["a"]
