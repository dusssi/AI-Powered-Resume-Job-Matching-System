"""Shared SQLAlchemy column types.

PostgreSQL deployments store JSON payloads as ``JSONB`` (indexable, normalised)
while SQLite test databases keep the plain ``JSON`` type. Every model that owns
a JSON column uses these helpers so ORM metadata, ``create_all`` and the SQL
migrations can never drift apart again.
"""
from __future__ import annotations

from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB


def json_type():
    """JSON on SQLite, JSONB on PostgreSQL."""

    return JSON().with_variant(JSONB, "postgresql")
