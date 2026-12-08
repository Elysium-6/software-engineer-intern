import os
import sqlite3
import uuid
from typing import List, Optional

DB_NAME = os.getenv("DATABASE_PATH", "app.db")

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS batches (
        id TEXT PRIMARY KEY,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Create Cases Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cases (
        id TEXT PRIMARY KEY,
        batch_id TEXT,
        case_ref TEXT UNIQUE,
        applicant_name TEXT,
        id_number TEXT,
        dob TEXT,
        issue_date TEXT,
        image_ref TEXT,
        status TEXT DEFAULT 'pending',
        FOREIGN KEY (batch_id) REFERENCES batches(id)
    )
    """)

    cursor.execute("PRAGMA table_info(cases)")
    columns = [info[1] for info in cursor.fetchall()]

    if "ocr_data" not in columns:
        cursor.execute("ALTER TABLE cases ADD COLUMN ocr_data TEXT")
    if "failure_reason" not in columns:
        cursor.execute("ALTER TABLE cases ADD COLUMN failure_reason TEXT")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exports (
        id TEXT PRIMARY KEY,
        batch_id TEXT,
        idempotency_key TEXT UNIQUE,
        status TEXT,
        receipt_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


def save_batch_to_db(batch_id: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO batches (id) VALUES (?)", (batch_id,))
    conn.commit()
    conn.close()

def save_cases_to_db(batch_id: str, valid_cases: list):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Prepare a list of tuples for bulk insertion
    case_data = []
    for case in valid_cases:
        case_data.append((
            str(uuid.uuid4()),  # Generate an ID for the case
            batch_id,
            case.case_ref,
            case.applicant_name,
            case.id_number,
            case.dob.isoformat(),  # Convert date to string
            case.issue_date.isoformat(),
            case.image_ref,
            "pending"  # Default status
        ))

    cursor.executemany("""
        INSERT INTO cases (id, batch_id, case_ref, applicant_name, id_number, dob, issue_date, image_ref, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, case_data)

    conn.commit()
    conn.close()

def get_batch_status_count(batch_id : str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT status, COUNT(*)
    FROM cases
    WHERE batch_id = ?
    GROUP BY status
    """, tuple([batch_id]))

    results = cursor.fetchall()
    conn.close()

    return {row[0] : row[1] for row in results}

def get_batch_cases(batch_id : str, status : Optional[str] = None, page : int = 1, page_size : int = 10):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = "SELECT * FROM cases WHERE batch_id = ?"
    params = [batch_id]

    if status:
        query += " AND status = ?"
        params.append(status)

    offset = (page - 1) * page_size
    query += " LIMIT ? OFFSET ?"
    params.extend([page_size, offset])

    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()

    # Convert sqlite3.Row objects to standard dictionaries
    cases = [dict(row) for row in rows]

    # Check if the batch actually exists (for the 404 check)
    cursor.execute("SELECT id FROM batches WHERE id = ?", (batch_id,))
    batch_exists = cursor.fetchone() is not None

    conn.close()

    return cases, batch_exists

def get_case_by_id(case_id: str):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    row = cursor.fetchone()
    conn.close()

    return dict(row) if row else None

def update_case_status(case_id: str, new_status: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE cases SET status = ? WHERE id = ?", (new_status, case_id))
    conn.commit()
    conn.close()

def update_case_ocr(case_id: str, ocr_data: str, status: str, failure_reason: str = None):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE cases 
        SET ocr_data = ?, status = ?, failure_reason = ? 
        WHERE id = ?
    """, (ocr_data, status, failure_reason, case_id))
    conn.commit()
    conn.close()

def get_pending_cases_for_batch(batch_id: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, case_ref, image_ref FROM cases WHERE batch_id = ? AND status = 'pending'", (batch_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "case_ref": r[1], "image_ref": r[2]} for r in rows]

def get_cases_by_status(batch_id: str, status: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cases WHERE batch_id = ? AND status = ?", (batch_id, status))
    rows = cursor.fetchall()
    conn.close()
    return rows

def mark_cases_exported(case_ids: list, batch_id: str, export_id: str, idempotency_key: str, receipt_id: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Mark cases as exported
    for case_id in case_ids:
        cursor.execute("UPDATE cases SET status = 'exported' WHERE id = ?", (case_id,))

    # Record the export
    cursor.execute("""
        INSERT INTO exports (id, batch_id, idempotency_key, status, receipt_id) 
        VALUES (?, ?, ?, 'delivered', ?)
    """, (export_id, batch_id, idempotency_key, receipt_id))

    conn.commit()
    conn.close()

init_db()