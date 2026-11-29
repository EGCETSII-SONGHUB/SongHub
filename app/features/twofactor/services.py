class TwoFactorService:
    """Interfaz de la 2FA (#200)."""

    def is_enabled(self, user) -> bool:
        """True si el usuario tiene la 2FA activada."""
        raise NotImplementedError

    def generate_secret(self) -> str:
        """Secreto TOTP nuevo (base32) para mostrar en el QR de activación."""
        raise NotImplementedError

    def get_provisioning_uri(self, user, secret: str) -> str:
        """URI otpauth:// que se codifica en el QR."""
        raise NotImplementedError

    def get_qr_code_base64(self, provisioning_uri: str) -> str:
        """QR en PNG y base64, para <img src="data:image/png;base64,...">."""
        raise NotImplementedError

    def enable(self, user, secret: str, code: str) -> list[str] | None:
        """Activa la 2FA si el primer código es válido.

        Devuelve los códigos de recuperación en
        claro (se muestran una sola vez),
        o None si el código no es válido.
        """
        raise NotImplementedError

    def disable(self, user, code: str) -> bool:
        """Desactiva la 2FA si el código TOTP actual es válido."""
        raise NotImplementedError

    def verify_login_code(self, user, code: str) -> bool:
        """Segundo paso del login: acepta un código TOTP o
        un código de recuperación sin usar."""
        raise NotImplementedError
