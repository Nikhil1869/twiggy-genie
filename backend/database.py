"""PostgreSQL is the sole durable store. Use Neon's pooled URL in production."""

import os
from functools import lru_cache

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.pool import NullPool

metadata = MetaData()
restaurants = Table(
    "restaurants",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("city", String, nullable=False, index=True),
    Column("cuisine", String, nullable=False),
    Column("lat", Float, nullable=False),
    Column("lng", Float, nullable=False),
    Column("rating", Float, nullable=False),
    Column("is_open", Boolean, nullable=False),
    Column("open_hours", String, nullable=False),
    Column("price_band", Integer, nullable=False),
)
dishes = Table(
    "dishes",
    metadata,
    Column("id", String, primary_key=True),
    Column("restaurant_id", ForeignKey("restaurants.id"), nullable=False, index=True),
    Column("name", String, nullable=False),
    Column("veg_type", String, nullable=False),
    Column("jain_friendly", Boolean, nullable=False),
    Column("spice_level", Integer, nullable=False),
    Column("allergens", JSONB, nullable=False),
    Column("price", Integer, nullable=False),
    Column("prep_minutes", Integer, nullable=False),
    Column("rating", Float, nullable=False),
)
users = Table(
    "users",
    metadata,
    Column("id", String, primary_key=True),
    Column("email", String, unique=True),
    Column("password_hash", String),
    Column("profile", JSONB, nullable=False),
    Column("revision", Integer, nullable=False, server_default="1"),
)
sessions = Table(
    "sessions",
    metadata,
    Column("digest", String, primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
)
carts = Table(
    "carts",
    metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("revision", Integer, nullable=False, server_default="0"),
    Column("items", JSONB, nullable=False),
)


@lru_cache
def database():
    url = os.environ["DATABASE_URL"].replace("postgres://", "postgresql://", 1)
    url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    if not url.startswith("postgresql+psycopg://"):
        raise ValueError("PostgreSQL is required")
    return create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 8},
    )


# The user row is the first lock for all mutations, including profile changes.
checkouts = Table(
    "checkouts",
    metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("state", JSONB, nullable=False),
)
orders = Table(
    "orders",
    metadata,
    Column("id", String, primary_key=True),
    Column("user_id", ForeignKey("users.id"), nullable=False, index=True),
    Column("confirmation_id", String, unique=True, nullable=False),
    Column("snapshot", JSONB, nullable=False),
    Column("placed_at", DateTime(timezone=True), nullable=False),
    Column("cancelled_at", DateTime(timezone=True)),
)
usage = Table(
    "model_usage",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("user_id", ForeignKey("users.id"), nullable=False, index=True),
    Column("started_at", DateTime(timezone=True), nullable=False, index=True),
    Column("tokens", Integer, nullable=False),
    Column("details", JSONB, nullable=False),
)
