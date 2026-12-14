from datetime import datetime, timezone

from app import db
from app.features.auth.models import User


class TwoFactorConfig(db.Model):
    __tablename__ = "two_factor_config"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    secret = db.Column(db.String(32), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    user = db.relationship(User)

    def __repr__(self):
        return f"TwoFactorConfig<user={self.user_id}, enabled={self.enabled}>"


class RecoveryCode(db.Model):
    __tablename__ = "two_factor_recovery_code"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    code_hash = db.Column(db.String(256), nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship(User)

    def __repr__(self):
        return f"RecoveryCode<{self.id}, user={self.user_id}, used={self.used_at is not None}>"
