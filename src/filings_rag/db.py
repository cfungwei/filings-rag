"""Database connections, one role per job. See docs/adr/0002."""

import os
from typing import Literal

import psycopg

Role = Literal["owner", "app", "eval"]


def connect(role: Role) -> psycopg.Connection:
    """Connect as `owner` (ingest), `app` (answering) or `eval` (scoring and training).

    The defaults match compose.yaml.
    """
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=os.environ.get("DB_PORT", "5432"),
        dbname="filings",
        user=f"filings_{role}",
        password=os.environ.get(f"{role.upper()}_DB_PASSWORD", role),
        connect_timeout=5,
    )
