import pytest

from backend.config import normalize_database_url


@pytest.mark.parametrize(("database_url", "expected"), [
    (
        "postgres://user:pass@host:5432/db",
        "postgresql+psycopg://user:pass@host:5432/db",
    ),
    (
        "postgresql://user:pass@host:5432/db",
        "postgresql+psycopg://user:pass@host:5432/db",
    ),
    (
        "postgresql+psycopg://user:pass@host:5432/db",
        "postgresql+psycopg://user:pass@host:5432/db",
    ),
    ("sqlite:///new_year.db", "sqlite:///new_year.db"),
])
def test_normalize_database_url(database_url, expected):
    assert normalize_database_url(database_url) == expected
