import os
from contextlib import contextmanager
from typing import Iterator
import psycopg
from psycopg.rows import dict_row

DEFAULT_DATABASE_URL = "postgresql://wiremit:wiremit_dev_pass@localhost:5432/wiremit_transfers"


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(get_database_url(), row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
