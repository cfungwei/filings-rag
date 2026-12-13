"""These need the database: docker compose up -d --wait"""

import psycopg
import pytest

from filings_rag.db import connect


@pytest.fixture
def owner():
    """An owner connection with a table in each schema, rolled back afterwards."""
    with connect("owner") as conn:
        conn.execute("CREATE TABLE filings.probe AS SELECT 1 AS n")
        conn.execute("CREATE TABLE xbrl.probe AS SELECT 1 AS n")
        yield conn
        conn.rollback()


@pytest.mark.parametrize("role", ["owner", "app", "eval"])
def test_each_role_can_log_in(role):
    with connect(role) as conn:
        assert conn.execute("SELECT current_user").fetchone() == (f"filings_{role}",)


def test_app_role_cannot_read_xbrl_facts(owner):
    owner.execute("SET LOCAL ROLE filings_app")
    assert owner.execute("SELECT n FROM filings.probe").fetchone() == (1,)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        owner.execute("SELECT n FROM xbrl.probe")


def test_eval_role_can_read_both(owner):
    owner.execute("SET LOCAL ROLE filings_eval")
    assert owner.execute("SELECT n FROM filings.probe").fetchone() == (1,)
    assert owner.execute("SELECT n FROM xbrl.probe").fetchone() == (1,)


@pytest.mark.parametrize("role", ["app", "eval"])
def test_reading_roles_cannot_write(owner, role):
    owner.execute(f"SET LOCAL ROLE filings_{role}")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        owner.execute("INSERT INTO filings.probe VALUES (2)")


def test_pgvector_measures_distance():
    with connect("app") as conn:
        assert conn.execute("SELECT '[0,0]'::vector <-> '[3,4]'::vector").fetchone() == (5.0,)
