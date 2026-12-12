import os

import psycopg
import pytest

DEFAULT_URL = "postgresql://venturegraph:venturegraph@localhost:5432/venturegraph"


@pytest.mark.integration
def test_pg_trgm_available():
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_URL)) as conn:
        (score,) = conn.execute("SELECT similarity('openai', 'open ai')").fetchone()
    assert score > 0.3
