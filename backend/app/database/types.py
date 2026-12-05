"""
Cross-database compatible column types.
Automatically uses native types for PostgreSQL, fallback for SQLite.
"""
from sqlalchemy import String, Text
from sqlalchemy.types import TypeDecorator
import uuid
import json


class GUID(TypeDecorator):
    """UUID that works with both PostgreSQL (native UUID) and SQLite (String)."""
    impl = String(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return str(value)
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return uuid.UUID(str(value))

    def __repr__(self):
        return "GUID()"


class JSONText(TypeDecorator):
    """JSON that works with both PostgreSQL (native JSONB) and SQLite (Text)."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value  # PostgreSQL handles native JSON
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value  # Already deserialized
        if isinstance(value, (dict, list)):
            return value
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return value


def get_uuid_type():
    """Return appropriate UUID column type."""
    return GUID()


def get_json_type():
    """Return appropriate JSON column type."""
    return JSONText()
