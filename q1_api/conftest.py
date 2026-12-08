import os

import pytest
import sqlite3

from fastapi.testclient import TestClient

from app.main import app
from q1_api.app import database

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"

    # original_connect = sqlite3.connect
    # def mock_connect(db_path, *args, **kwargs):
    #     # If the app tries to connect to "app.db", force it to the temp file instead
    #     if str(db_path) == "app.db":
    #         return original_connect(str(db_file), *args, **kwargs)
    #     return original_connect(db_path, *args, **kwargs)

    # Override the DB_NAME in database module
    monkeypatch.setattr(database, "DB_NAME", str(db_file))
    print("[TEST SETUP] DB_NAME overridden")

    # Initialize tables in the temp DB
    database.init_db()
    print("[TEST SETUP] Test DB initialised")

    conn = sqlite3.connect(database.DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='batches';")
    if cursor.fetchone():
        print("[TEST SETUP] Verified: 'batches' table exists.")
    else:
        print("[TEST SETUP] ERROR: 'batches' table was NOT created!")
    conn.close()

    yield

    if os.path.exists(db_file):
        os.remove(db_file)


@pytest.fixture
def client():
    """Provides the TestClient."""
    return TestClient(app)