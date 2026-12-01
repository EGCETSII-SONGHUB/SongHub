import base64
import io
import secrets
from datetime import datetime, timezone

import pyotp
import qrcode
from splent_framework.services.BaseService import BaseService
from werkzeug.security import check_password_hash, generate_password_hash

from app.features.twofactor.repositories import RecoveryCodeRepository, TwoFactorConfigRepository

ISSUER_NAME = "SongHub"
RECOVERY_CODES_COUNT = 10
LOGIN_SESSION_KEY = "twofactor_login"


class TwoFactorService(BaseService):
    """Lógica de la 2FA (#200): TOTP, códigos de recuperación, activar y desactivar."""

    def __init__(self):
        super().__init__(TwoFactorConfigRepository())
        self.recovery_code_repository = RecoveryCodeRepository()

    # --- TOTP -----------------------------------------------------------

    def get_config(self, user):
        return self.repository.get_by_user_id(user.id)

    def is_enabled(self, user) -> bool:
        config = self.get_config(user)
        return config is not None and config.enabled

    def generate_secret(self) -> str:
        return pyotp.random_base32()

    def get_provisioning_uri(self, user, secret: str) -> str:
        return pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=ISSUER_NAME)

    def get_qr_code_base64(self, provisioning_uri: str) -> str:
        """Devuelve el QR como PNG en base64, listo para <img src="data:image/png;base64,...">."""
        buffer = io.BytesIO()
        qrcode.make(provisioning_uri).save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("ascii")

    def verify_totp(self, secret: str, code: str) -> bool:
        if not secret or not code:
            return False
        return pyotp.TOTP(secret).verify(code.strip().replace(" ", ""), valid_window=1)

    # --- Activar y desactivar ---------------------------------------------

    def enable(self, user, secret: str, code: str) -> list[str] | None:
        """Activa la 2FA si el primer código es válido.

        Devuelve los códigos de recuperación en claro (solo se muestran una vez)
        o None si el código no es válido.
        """
        if not self.verify_totp(secret, code):
            return None

        config = self.get_config(user)
        if config is None:
            self.repository.create(commit=False, user_id=user.id, secret=secret, enabled=True)
        else:
            config.secret = secret
            config.enabled = True

        recovery_codes = self._replace_recovery_codes(user)
        self.repository.session.commit()
        return recovery_codes

    def disable(self, user, code: str) -> bool:
        """Desactiva la 2FA si el código TOTP actual es válido."""
        config = self.get_config(user)
        if config is None or not config.enabled or not self.verify_totp(config.secret, code):
            return False

        self.recovery_code_repository.delete_all_by_user_id(user.id, commit=False)
        self.repository.session.delete(config)
        self.repository.session.commit()
        return True

    # --- Login ------------------------------------------------------------

    def verify_login_code(self, user, code: str) -> bool:
        """Acepta un código TOTP o un código de recuperación sin usar."""
        config = self.get_config(user)
        if config is None or not config.enabled:
            return False
        if self.verify_totp(config.secret, code):
            return True
        return self.use_recovery_code(user, code)

    # --- Códigos de recuperación -------------------------------------------

    def generate_recovery_codes(self, user) -> list[str]:
        """Sustituye los códigos de recuperación del usuario y devuelve los nuevos en claro."""
        recovery_codes = self._replace_recovery_codes(user)
        self.repository.session.commit()
        return recovery_codes

    def use_recovery_code(self, user, code: str) -> bool:
        """Marca como usado el código si coincide con uno sin usar. Cada código sirve una sola vez."""
        if not code:
            return False
        normalized = self._normalize_recovery_code(code)
        for recovery_code in self.recovery_code_repository.get_unused_by_user_id(user.id):
            if check_password_hash(recovery_code.code_hash, normalized):
                recovery_code.used_at = datetime.now(timezone.utc)
                self.repository.session.commit()
                return True
        return False

    def _replace_recovery_codes(self, user) -> list[str]:
        self.recovery_code_repository.delete_all_by_user_id(user.id, commit=False)
        plain_codes = [self._new_recovery_code() for _ in range(RECOVERY_CODES_COUNT)]
        for plain_code in plain_codes:
            self.recovery_code_repository.create(
                commit=False,
                user_id=user.id,
                code_hash=generate_password_hash(self._normalize_recovery_code(plain_code)),
            )
        return plain_codes

    @staticmethod
    def _new_recovery_code() -> str:
        raw = secrets.token_hex(5)
        return f"{raw[:5]}-{raw[5:]}"

    @staticmethod
    def _normalize_recovery_code(code: str) -> str:
        return code.strip().lower().replace(" ", "")
