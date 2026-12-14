from splent_framework.repositories.BaseRepository import BaseRepository
from sqlalchemy import select

from app.features.twofactor.models import RecoveryCode, TwoFactorConfig


class TwoFactorConfigRepository(BaseRepository):
    def __init__(self):
        super().__init__(TwoFactorConfig)

    def get_by_user_id(self, user_id: int) -> TwoFactorConfig | None:
        stmt = select(TwoFactorConfig).where(TwoFactorConfig.user_id == user_id)
        return self.session.scalars(stmt).first()


class RecoveryCodeRepository(BaseRepository):
    def __init__(self):
        super().__init__(RecoveryCode)

    def get_unused_by_user_id(self, user_id: int) -> list[RecoveryCode]:
        stmt = select(RecoveryCode).where(RecoveryCode.user_id == user_id, RecoveryCode.used_at.is_(None))
        return list(self.session.scalars(stmt).all())

    def delete_all_by_user_id(self, user_id: int, commit: bool = True) -> None:
        for code in self.get_by_column("user_id", user_id):
            self.session.delete(code)
        if commit:
            self.session.commit()
