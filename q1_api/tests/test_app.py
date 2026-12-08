"""Module 1 tests. Replace the smoke test below with your real suite.

Required by Q1.3:
- a CSV with dirty rows (accepted/rejected counts + per-row reasons)
- the happy-path lifecycle: upload -> stage 1 review -> stage 2 review
- at least three invalid transitions -> 409
"""
import io
import uuid
import sqlite3
from q1_api.app import database

def test_invalid_csv_import(client):
    """Q1.3 Requirement 1: Import of invalid CSV rows (counts and reasons)"""

    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Test User,TEST-ID-1,1990-01-01,2020-01-01,id_1.jpg\n"  # Valid
        "APPL-002,,TEST-ID-2,1990-01-01,2020-01-01,id_2.jpg\n"  # Missing name
        "APPL-003,Test User,TEST-ID-3,INVALID-DATE,2020-01-01,id_3.jpg\n"  # Invalid date
        "APPL-001,Test Dup,TEST-ID-4,1990-01-01,2020-01-01,id_4.jpg\n"  # Duplicate case_ref
    )

    files = {"file": ("test.csv", csv_content, "text/csv")}
    response = client.post("/api/batches", files=files)

    assert response.status_code == 200
    data = response.json()

    #Correct Result
    assert data["accepted_count"] == 1
    assert data["rejected_count"] == 3

    rejected = data["rejected_rows"]
    assert rejected[0]["row_number"] == 3
    assert "name" in rejected[0]["reject_reason"].lower() or "min_length" in rejected[0]["reject_reason"].lower()

    assert rejected[1]["row_number"] == 4
    assert "Invalid Data" in rejected[1]["reject_reason"] or "date" in rejected[1]["reject_reason"].lower()

    assert rejected[2]["row_number"] == 5
    assert "Duplicate" in rejected[2]["reject_reason"]

def test_successful_case_lifecycle(client):
    """Q1.3 Requirement 2: The successful case lifecycle."""

    # Insert a case directly into the DB with status 'ocr_done' (Since OCR isn't built yet, we simulate it being done)
    case_id = str(uuid.uuid4())
    batch_id = str(uuid.uuid4())

    conn = sqlite3.connect(database.DB_NAME)
    print(f"\n[TEST] Connecting to DB: {database.DB_NAME}")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO batches (id) VALUES (?)", (batch_id,))
    cursor.execute("""
        INSERT INTO cases (id, batch_id, case_ref, status) 
        VALUES (?, ?, 'APPL-LIFECYCLE', 'ocr_done')
    """, (case_id, batch_id))
    conn.commit()
    conn.close()

    # Stage 1 Approve
    res1 = client.post(f"/api/cases/{case_id}/review", json={"stage": 1, "decision": "approve"})
    assert res1.status_code == 200
    assert res1.json()["new_status"] == "stage1_approved"

    # Stage 2 Approve
    res2 = client.post(f"/api/cases/{case_id}/review", json={"stage": 2, "decision": "approve"})
    assert res2.status_code == 200
    assert res2.json()["new_status"] == "stage2_approved"

    # Verify final DB state
    conn = sqlite3.connect(database.DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT status FROM cases WHERE id = ?", (case_id,))
    assert cursor.fetchone()[0] == "stage2_approved"
    conn.close()

def test_invalid_transitions(client):
    """Q1.3 Requirement 3: At least three invalid transitions returning 409."""

    case_id = str(uuid.uuid4())
    batch_id = str(uuid.uuid4())

    conn = sqlite3.connect(database.DB_NAME)
    print(f"\n[TEST] Connecting to DB: {database.DB_NAME}")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO batches (id) VALUES (?)", (batch_id,))
    cursor.execute("""
        INSERT INTO cases (id, batch_id, case_ref, status) 
        VALUES (?, ?, 'APPL-BAD-TRANSITION', 'ocr_done')
    """, (case_id, batch_id))
    conn.commit()
    conn.close()

    # Transition 1: Try Stage 2 before Stage 1 is approved
    res1 = client.post(f"/api/cases/{case_id}/review", json={"stage": 2, "decision": "approve"})
    assert res1.status_code == 409
    assert "Invalid transition" in res1.json()["detail"]

    # Approve Stage 1 to advance status to 'stage1_approved'
    client.post(f"/api/cases/{case_id}/review", json={"stage": 1, "decision": "approve"})

    # Transition 2: Repeat Stage 1 decision (already approved)
    res2 = client.post(f"/api/cases/{case_id}/review", json={"stage": 1, "decision": "approve"})
    assert res2.status_code == 409
    assert "Invalid transition" in res2.json()["detail"]

    # Transition 3: Try to review an 'ocr_failed' case
    failed_case_id = str(uuid.uuid4())
    conn = sqlite3.connect(database.DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO cases (id, batch_id, case_ref, status) 
        VALUES (?, ?, 'APPL-OCR-FAIL', 'ocr_failed')
    """, (failed_case_id, batch_id))
    conn.commit()
    conn.close()

    res3 = client.post(f"/api/cases/{failed_case_id}/review", json={"stage": 1, "decision": "approve"})
    assert res3.status_code == 409
    assert "Invalid transition" in res3.json()["detail"]