# TODO: image for YOUR api service (compose service name: api).
# Expectations: python:3.12-slim or similar; install requirements.txt;
# copy q1_api/ in; serve app.main:app on port 8000.
# The compose build context is the REPO ROOT, so COPY paths start from there.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ../q1_api /app/q1_api
COPY ../data /app/data

WORKDIR /app/q1_api

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
