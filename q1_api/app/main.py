"""Securities account identity verification: API entry point.

Keep the ASGI entry point importable as `app.main:app` from q1_api/.
Organize application modules within this package. The repository README
defines fixed paths and names in section 2.
"""
import json
import sqlite3
import uuid
from typing import Optional
import csv
import io
import httpx
import time
import os

from fastapi import FastAPI, UploadFile, File, Query, HTTPException, BackgroundTasks

from .models.batch_response import RejectedRow, BatchResponse
from .models.valid_row import ValidRow
from .models.review import ReviewRequest
from .ocr_client import process_single_case_ocr

from . import database

ONBOARDING_URL = os.getenv("ONBOARDING_URL", "http://localhost:9200/ingest")
TRANSITIONS = {
    # --- Initial ---
    "pending": {
        "ocr_success": "ocr_done",
        "ocr_fail": "ocr_failed"
    },
    # --- Review Stage 1 ---
    "ocr_done": {
        (1, "approve"): "stage1_approved",
        (1, "reject"): "stage1_rejected",
    },
    # --- Review Stage 2 ---
    "stage1_approved": {
        (2, "approve"): "stage2_approved",
        (2, "reject"): "stage2_rejected",
    },
    # --- Export ---
    "stage2_approved": {
        "export": "exported"
    }
}

app = FastAPI(title="Securities Account Identity Verification")

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/ready")
def ready_check():
    try:
        conn = sqlite3.connect(database.DB_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        conn.close()
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database not reachable: {str(e)}")

# UploadFile was used because it is environment agnostic and prevents things like path injection, also easier for development and testing through SwaggerUI
@app.post("/api/batches")
async def batches(file: UploadFile = File(...)):
    contents = await file.read()
    csv_text = contents.decode("utf-8")
    reader =  csv.DictReader(io.StringIO(csv_text))

    batch_id = str(uuid.uuid4()) #for prototype purposes, convert to string

    accepted_count = 0
    rejected_count = 0
    accepted_rows = []
    rejected_rows = []

    seen_cases = set()

    for row_num, row in enumerate(reader, start=2): #row 1 headers
        try:
            valid_row = ValidRow(**row)

            if valid_row.case_ref in seen_cases:
                raise ValueError("Duplicate case ref")
            seen_cases.add(valid_row.case_ref)

            accepted_rows.append(valid_row)
            accepted_count += 1

        except ValueError as err:
            rejected_count += 1
            failed_case_ref = row.get("case_ref", "UNKNOWN")

            if str(err) == "Duplicate case ref":
                reason = f"Error Type: Duplicate | Details: {failed_case_ref} has appeared before"
            else:
                reason = f"Error Type: Invalid Data | Details: {str(err)}"

            rejected_rows.append(RejectedRow(row_number=row_num, reject_reason=reason))

    try:
        database.save_batch_to_db(batch_id)
        database.save_cases_to_db(batch_id, accepted_rows)
    except sqlite3.IntegrityError as err:
        raise HTTPException(status_code=400, detail="One or more case references in this CSV have already been uploaded previously in another batch")

    return BatchResponse(batch_id = batch_id, accepted_count = accepted_count, rejected_count = rejected_count, rejected_rows = rejected_rows)

@app.get("/api/batches/{id}")
async def batchesStatusCountById(id : str):
    result = database.get_batch_status_count(batch_id = id)

    return {
        "batch_id" : id,
        "status_counts" : result
    }

@app.get("/api/batches/{id}/cases")
def casesByBatch(
        id : str,
        status : Optional[str] = Query(None, description="Filter by status"),
        page : int = Query(1, ge=1),
        page_size : int = Query(10, ge=2),
):
    result, batch_exists = database.get_batch_cases(
        batch_id = id,
        status = status,
        page = page,
        page_size = page_size
    )

    if not batch_exists:
        raise HTTPException(status_code=404, detail="Batch not found")

    return result

@app.post("/api/cases/{id}/review")
def reviewCase(id : str, request : ReviewRequest):
    case = database.get_case_by_id(id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    current_status = case["status"]
    transition_key = (request.stage, request.decision)

    if current_status not in TRANSITIONS or transition_key not in TRANSITIONS[current_status]:
        raise HTTPException(
            status_code=409,
            detail=f"Invalid transition. Cannot perform stage {request.stage} '{request.decision}' on a case with status '{current_status}'."
        )

    new_status = TRANSITIONS[current_status][transition_key]
    database.update_case_status(id, new_status)

    return {
        "message": "Review processed successfully",
        "case_id": id,
        "old_status": current_status,
        "new_status": new_status
    }

@app.post("/api/batches/{id}/process")
def process_batch(id: str, background_tasks: BackgroundTasks):
    cases = database.get_pending_cases_for_batch(id)
    if not cases:
        raise HTTPException(status_code=400, detail="No pending cases found for this batch")

    # Add to background tasks and return immediately
    background_tasks.add_task(run_ocr_background_task, cases)

    return {
        "message": f"Processing started for {len(cases)} cases",
        "status": "processing"
    }

def run_ocr_background_task(cases : list):
    for case in cases:
        status, result = process_single_case_ocr(case["case_ref"], case["image_ref"])

        if status == "ocr_done":
            # Save JSON string to DB
            database.update_case_ocr(case["id"], json.dumps(result), "ocr_done")
        else:
            # Save failure reason to DB
            database.update_case_ocr(case["id"], None, "ocr_failed", failure_reason=result)


@app.post("/api/batches/{id}/export")
def export_batch(id: str):
    # Fetch only approved cases (naturally excludes previous exports)
    approved_cases = database.get_cases_by_status(id, "stage2_approved")
    if not approved_cases:
        raise HTTPException(status_code=400, detail="No approved cases available for export")

    # Generate CSV in memory
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    # Write headers
    writer.writerow(["case_ref", "applicant_name", "id_number", "dob", "issue_date", "image_ref"])
    # Write rows (adjust indices based on your DB schema)
    for case in approved_cases:
        writer.writerow([case[2], case[3], case[4], case[5], case[6], case[7]])

    csv_bytes = csv_buffer.getvalue().encode('utf-8')

    export_id = str(uuid.uuid4())
    idempotency_key = f"export-{id}-{export_id}"
    file_name = f"EXPORT-{id}-{export_id[:8]}.csv"

    headers = {
        "Idempotency-Key": idempotency_key,
        "X-File-Name": file_name,
        "Content-Type": "text/csv"
    }

    MAX_RETRIES = 3
    for attempt in range(MAX_RETRIES):
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.post(ONBOARDING_URL, content=csv_bytes, headers=headers)
                receipt = res.json()
                receipt_id = receipt.get("delivery_id")
                print(receipt_id)
                if res.status_code == 200:
                    case_ids = [c[0] for c in approved_cases]  # index 0 is the UUID
                    database.mark_cases_exported(case_ids = case_ids, batch_id = id, export_id = export_id, idempotency_key = idempotency_key, receipt_id = receipt_id)

                    return {
                        "message": "Export successful",
                        "receipt": receipt
                    }
        except httpx.TimeoutException:
            pass  # Retry with the SAME idempotency key
        time.sleep(attempt + 1)

    raise HTTPException(status_code=500, detail="Failed to deliver export to onboarding service")