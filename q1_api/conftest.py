import os
import sys

# Force it to look inside app for database and main
q1_api_dir = os.path.abspath(os.path.dirname(__file__))
if q1_api_dir not in sys.path:
    sys.path.insert(0, q1_api_dir)

import pytest
import sqlite3

from fastapi.testclient import TestClient

from app.main import app
from app import database

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"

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
    return TestClient(app)