#!/usr/bin/env bash
# TODO Q3.3: back up the database to a timestamped file and keep only the
# 7 most recent backups. Must work while the system is running.
set -euo pipefail

# Create backup directory if it doesn't exist
BACKUP_DIR="$(dirname "$0")/backups"
mkdir -p "$BACKUP_DIR"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="$BACKUP_DIR/app_db_$TIMESTAMP.sqlite"

# Use sqlite3 .backup inside the container to safely back up a running DB
docker compose exec -T api sqlite3 /data/app.db ".backup '/tmp/backup.sqlite'"
docker compose cp api:/tmp/backup.sqlite "$BACKUP_FILE"
docker compose exec -T api rm /tmp/backup.sqlite

echo "Backup created: $BACKUP_FILE"

# Retention: Keep only the 7 most recent backups
ls -t "$BACKUP_DIR"/*.sqlite | tail -n +8 | xargs -r rm
echo "Cleanup complete. Retained the 7 most recent backups."