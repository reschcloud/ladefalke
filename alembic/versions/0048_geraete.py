# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Geräte, auf denen jemand angemeldet bleibt (ADR 0039)

Revision ID: 0048
Revises: 0047
Erstellt: 2026-12-26
"""
import sqlalchemy as sa
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "geraet",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("benutzer_id", sa.Integer(), sa.ForeignKey("benutzer.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("bezeichnung", sa.String(80), nullable=False),
        sa.Column("angemeldet_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("zuletzt_am", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_geraet_token_hash"),
    )
    op.create_index("ix_geraet_benutzer_id", "geraet", ["benutzer_id"])


def downgrade() -> None:
    op.drop_table("geraet")
