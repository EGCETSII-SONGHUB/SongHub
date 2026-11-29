"""Unit tests for the twofactor feature.

Pure logic only — no Flask app, no database. Anything that needs persistence
or the test client belongs in test_service.py or test_integration.py.
"""

import base64

import pyotp
import pytest

from app.features.twofactor.services import TwoFactorService

pytestmark = pytest.mark.unit


def test_generate_secret_is_base32():
    secret = TwoFactorService.__new__(TwoFactorService).generate_secret()
    assert len(secret) == 32
    pyotp.TOTP(secret).now()  # no lanza excepción si es base32 válido


def test_verify_totp_accepts_current_code():
    service = TwoFactorService.__new__(TwoFactorService)
    secret = pyotp.random_base32()
    assert service.verify_totp(secret, pyotp.TOTP(secret).now()) is True


def test_verify_totp_rejects_invalid_or_empty_code():
    service = TwoFactorService.__new__(TwoFactorService)
    secret = pyotp.random_base32()
    assert service.verify_totp(secret, "000000") is (pyotp.TOTP(secret).now() == "000000")
    assert service.verify_totp(secret, "") is False
    assert service.verify_totp(secret, None) is False


def test_qr_code_is_png_in_base64():
    service = TwoFactorService.__new__(TwoFactorService)
    png = base64.b64decode(service.get_qr_code_base64("otpauth://totp/SongHub:a@b.com?secret=ABC"))
    assert png.startswith(b"\x89PNG")


def test_recovery_code_format():
    code = TwoFactorService._new_recovery_code()
    assert len(code) == 11 and code[5] == "-"
