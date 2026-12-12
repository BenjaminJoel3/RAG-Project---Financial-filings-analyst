"""Shared fixtures."""

import os
import uuid

import psycopg
import pytest

from filings_rag.db import connect

DATABASE_URL = os.environ.get("DATABASE_URL")


@pytest.fixture()
def conn():
    """A fresh, empty database for one test; skipped without DATABASE_URL."""
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not set")
    admin = psycopg.connect(DATABASE_URL, autocommit=True)
    name = f"test_{uuid.uuid4().hex[:8]}"
    admin.execute(f"CREATE DATABASE {name}")
    url = psycopg.conninfo.make_conninfo(DATABASE_URL, dbname=name)
    connection = connect(url)
    yield connection
    connection.close()
    admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
    admin.close()
