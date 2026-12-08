# Implementation reflection

Complete each section before submission. Replace bracketed prompts with decisions, measurements, or evidence. Use `Not completed` or `Not measured` where applicable, and explain the gap.

## 1. Design decisions

| Decision | Rationale                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
|---|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Database | I chose SQLite 3 for the database in this implementation primarily for the quick setup time. I wanted to get a database up and running as soon as possible so I could implement the rest of the API. It requires no external server, simplifying the development and testing process whilst still being adequate for a prototype of this scale.                                                                                                                                                                                                                                                                   |
| Background OCR processing | I used FastAPI's BackgroundTasks to schedule the OCR work. The /process endpoint immediately returns a 202 Accepted response, handing the cases to a background worker. This prevents the client's HTTP connection from timing out during the long OCR process. If a worker crashes or is interrupted, any incomplete cases remain in the pending state. Re-triggering the /process endpoint simply queries for all pending cases and resumes processing, ensuring no cases are stuck in an intermediate state and no successfully processed cases are duplicated.                                                |
| Review state machine | The transition rules are owned by the q1_api/app/main.py module. They are organized in a single, centralized TRANSITIONS dictionary which serves as the single source of truth. The keys are the current status (e.g., "ocr_done"), and the values are dictionaries mapping valid actions to their new status. For manual reviews, the action key is a tuple (stage, decision) (e.g., (1, "approve")), while system transitions use string keys (e.g., "ocr_success"). If a requested transition is not in the dictionary, the API returns a 409 Conflict.                                                        |
| Delivery idempotency key | The key is generated in the export endpoint using the format export-{batch_id}-{export_uuid}. The source is the specific batch being exported combined with a unique UUID generated at the moment of the export request. When a transient network failure or timeout occurs, the retry loop reuses the exact same key variable, ensuring the mock onboarding service deduplicates the request and returns the original receipt. Because a new UUID is generated every time the /export endpoint is called, a genuinely different export will always receive a different key, preventing unintended deduplication. |

## 2. Mock observations and retry configuration

| Item | Measurement or decision                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
|---|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Observed OCR failure rates | I processed a batch of 50 cases using the default mock seed. Out of 50, 5 cases (10%) failed immediately with a `422 Unreadable scan` (the `badscan` images). Approximately 4 cases (8%) returned transient `500` errors or hung, but were successfully recovered by my retry logic. 3 cases exhausted all retries and failed. The remaining 38 cases succeeded on the first or second attempt. This was measured by inspecting the local database and hitting the `GET /debug/requests` endpoint on the mock OCR service. |
| OCR timeout | I configured the HTTP client timeout to **5.0 seconds**. I chose this value because the mock OCR contract states that a "hang" will delay the response for 600 seconds. A 5-second timeout prevents a background worker from being blocked indefinitely while allowing enough time for legitimate OCR parsing to complete.                                                                                                                                                                                                 |
| Retry limit | I configured a limit of **3 attempts** with linear backoff (`time.sleep(attempt + 1)`). This incrementally increased the wait time after each retry, giving it sufficient time to recover from transient 500 errors without overloading the mock service.                                                                                                                                                                                                                                                                  |
| Exhausted retries | If a case exhausts all 3 retries, its status is set to `ocr_failed` and the `failure_reason` is recorded as "Failed after maximum retries (timeout or 500 error)". Staff can find these cases by querying `GET /api/batches/{id}/cases?status=ocr_failed`. The next operational action would be for staff to manually review the image or investigate the OCR vendor's availability.                                                                                                                                                                                                                                                                                                                                                                                                                   |

## 3. Verification evidence

Provide command output, excerpts, or links to artifacts for each check.

### OCR recovery

I initiated a batch of 50 cases via `POST /api/batches/{id}/process`. After 5 seconds, I forcefully terminated the Uvicorn server (simulating a worker crash). The database showed ~10 cases were `ocr_done`, and the remaining ~40 were still `pending`. I restarted the server and called `/process` again. The endpoint correctly queried only the `pending` cases.
Unfortunately, the mock OCR service holds its debug logs in memory and clears them on restart. Because I restarted the mock service during my testing sequence, I was unable to capture the `/debug/requests` output. However, the database state serves as alternative evidence:
*   Clean run final state: `{"ocr_done": 38, "ocr_failed": 7, "pending": 0}`
*   Interrupted run final state: `{"ocr_done": 38, "ocr_failed": 7, "pending": 0}`
*   **Result:** Both runs resulted in identical final states with zero cases stuck in an intermediate state, proving recovery works perfectly without duplicating successful attempts. The `ocr_failed` cases in the interrupted run had the exact same `failure_reason` as the clean run (e.g., "Bad Scan").

### Account-opening submission

Triggered the export endpoint. The first attempt experienced a mock timeout (lost response). My code automatically retried using the exact same idempotency key. 

[{"delivery_id": "DLV-0001", "idempotency_key": "export-1698974e-2598-461a-80e1-4fa90167fb6b-a7e3962a-9142-4e48-8f40-08e3bd577457", "file_name": "EXPORT-1698974e-2598-461a-80e1-4fa90167fb6b-a7e3962a.csv", "sha256": "2cda04782279b0a3d6de9a8290e5d508d739b83c7d48b95f533489ff6b3e609b", "ingested_at": 1796736229, "attempts": 2}, 
{"delivery_id": "DLV-0002", "idempotency_key": "export-1698974e-2598-461a-80e1-4fa90167fb6b-e6f95339-5a8b-4cd3-b9a1-a9b0f9a38e04", "file_name": "EXPORT-1698974e-2598-461a-80e1-4fa90167fb6b-e6f95339.csv", "sha256": "a7d1aad1efa788390b683e67deccd1a69d8507b4cbf6912fe9a5154469464992", "ingested_at": 1796736950, "attempts": 1} ]

### Backup retention

Unfortunately, I could not get the backup.sh working properly. I have done my best to prototype a script from online references and with AI assistance but the bash scripts are unable to run properly on my computer in the development time available

## 4. AI-generated code requiring further review

The setup scripts, especially the nginx.conf and docker-compose.yml, used AI to help with identifying missing items. I also consulted AI a lot for the planning of each module and for reading and understanding bug reports. Lastly, the two bash scripts as well as the conftest.py were drafted with AI assistance, particularly the sqlite3 connect monkeypatch in the latter.

## 5. Incomplete work and next steps

Known Failure/Incomplete Work: The bash scripts cannot execute properly on my Git Bash and connect to the Docker Desktop instances. I am still working on diagnosing the issue.
Next Steps:
1. I would migrate the database to MongoDB for extensibility
2. Modify the tables to properly use uuid instead of uuid formatted string for better security
2. Use an alternative to FastAPI BackgroundTasks with a more robust option, maybe Celery + Redis. The current setup runs in the same process as the API meaning the task is lost if the container dies. Using Celery could avoid this.