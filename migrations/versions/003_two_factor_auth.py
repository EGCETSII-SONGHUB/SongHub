"""Create two-factor authentication tables (#200).

Revision ID: 003_two_factor_auth
Revises: 3b9e5d27c4f0
"""

import sqlalchemy as sa
from alembic import op

revision = "003_two_factor_auth"
down_revision = "3b9e5d27c4f0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "two_factor_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False, unique=True),
        sa.Column("secret", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "two_factor_recovery_code",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("code_hash", sa.String(length=256), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_two_factor_recovery_code_user_id", "two_factor_recovery_code", ["user_id"])


def downgrade():
    op.drop_table("two_factor_recovery_code")
    op.drop_table("two_factor_config")
