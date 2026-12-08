import httpx
import time
import json
import os

OCR_URL = os.getenv("OCR_URL", "http://localhost:9100/ocr/parse")
TIMEOUT_SECONDS = 5.0
MAX_RETRIES = 3


def process_single_case_ocr(case_ref: str, image_ref: str):
    """Returns (status, data_or_reason)"""
    payload = {"case_id": case_ref, "image_ref": image_ref}

    for attempt in range(MAX_RETRIES):
        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
                response = client.post(OCR_URL, json=payload)

                # Success
                if response.status_code == 200:
                    return "ocr_done", response.json()

                # Unreadable (Bad Scan) - Do NOT retry
                elif response.status_code == 422:
                    reason = response.json().get("detail", "Unreadable scan")
                    return "ocr_failed", f"Bad Scan: {reason}"

                # Transient error - Retry
                elif response.status_code >= 500:
                    pass  # Fall through to the retry sleep

        except httpx.TimeoutException:
            pass  # Hang recorded, fall through to retry sleep

        # Backoff before next retry
        time.sleep(attempt + 1)

    return "ocr_failed", "Failed after maximum retries (timeout or 500 error)"