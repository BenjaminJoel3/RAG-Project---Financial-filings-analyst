import psycopg
import pytest

from filings_rag.db import connect


def test_missing_pgvector_gives_a_clear_error(monkeypatch):
    class FakeConn:
        closed = False

        def execute(self, sql):
            raise psycopg.errors.FeatureNotSupported('extension "vector" is not available')

        def close(self):
            self.closed = True

    fake = FakeConn()
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: fake)
    with pytest.raises(RuntimeError, match="pgvector"):
        connect("postgresql://example/filings")
    assert fake.closed
