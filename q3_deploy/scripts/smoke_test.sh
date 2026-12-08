#!/usr/bin/env bash
# Drives one batch end-to-end through nginx:
# upload -> process -> review -> export -> deliver, printing each step.
# `bash scripts/smoke_test.sh` must pass right after a clean
# `docker compose up --build`.
set -euo pipefail
BASE=${BASE:-http://localhost:8080}
# TODO: upload data/account_applications.csv, process the batch, approve a
# case through both stages, export, then print the batch counts.
echo "1. Uploading CSV..."
UPLOAD_RES=$(curl -s -F "file=@../data/account_applications.csv" $BASE/api/batches)
BATCH_ID=$(echo "$UPLOAD_RES" | python -c "import sys, json; print(json.load(sys.stdin)['batch_id'])")
echo "Batch ID: $BATCH_ID"

echo "2. Triggering OCR processing..."
curl -s -X POST $BASE/api/batches/$BATCH_ID/process > /dev/null

echo "Waiting for OCR to finish..."
while curl -s $BASE/api/batches/$BATCH_ID | grep -q '"pending":'; do
  sleep 1
done
echo "OCR finished"

echo "3. Fetching a case that passed OCR..."
CASES_RES=$(curl -s "$BASE/api/batches/$BATCH_ID/cases?status=ocr_done")
CASE_ID=$(echo "$CASES_RES" | python -c "import sys, json; print(json.load(sys.stdin)[0]['id'])")
echo "Reviewing Case ID: $CASE_ID"

echo "4. Approving Stage 1..."
curl -s -X POST $BASE/api/cases/$CASE_ID/review -H "Content-Type: application/json" -d '{"stage": 1, "decision": "approve"}' > /dev/null

echo "5. Approving Stage 2..."
curl -s -X POST $BASE/api/cases/$CASE_ID/review -H "Content-Type: application/json" -d '{"stage": 2, "decision": "approve"}' > /dev/null

echo "6. Exporting approved cases..."
EXPORT_RES=$(curl -s -X POST $BASE/api/batches/$BATCH_ID/export)
echo "Delivery Receipt: $EXPORT_RES"

echo "7. Final Batch Status:"
curl -s $BASE/api/batches/$BATCH_ID
echo ""
echo "Smoke test passed successfully"
