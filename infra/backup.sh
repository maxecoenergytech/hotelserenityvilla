#!/usr/bin/env bash
set -euo pipefail

# Nightly encrypted backup script for Frappe site + MariaDB + private ID files.
# Requires: bench, restic, and environment variables from .env.

SITE_NAME="${SITE_NAME:-hospitality.local}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/hospitality-erp}"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$BACKUP_DIR"

echo "[$TIMESTAMP] Running bench backup with files for $SITE_NAME..."
bench --site "$SITE_NAME" backup --with-files

echo "[$TIMESTAMP] Pushing encrypted snapshot to offsite restic repository..."
restic backup "/home/frappe/frappe-bench/sites/$SITE_NAME/private/backups" \
  "/home/frappe/frappe-bench/sites/$SITE_NAME/private/files" \
  --tag "nightly,$SITE_NAME"

echo "[$TIMESTAMP] Applying retention policy (30 daily, 12 monthly)..."
restic forget --keep-daily 30 --keep-monthly 12 --prune

echo "[$TIMESTAMP] Backup complete."
