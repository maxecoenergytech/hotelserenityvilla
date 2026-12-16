#!/usr/bin/env bash
set -euo pipefail

# Sync updates from GitHub onto the live native Frappe Bench server (zero Docker).
# Usage: DOMAIN=portal.yourhotel.com bash infra/sync-from-github.sh

DOMAIN="${DOMAIN:?Set DOMAIN (e.g. portal.yourhotel.com)}"
BENCH_DIR="${BENCH_DIR:-/home/frappe/frappe-bench}"
BRANCH="${BRANCH:-main}"

echo "Pulling latest code from GitHub ($BRANCH)..."
cd "$BENCH_DIR/custom-repo"
git fetch origin "$BRANCH"
git checkout "$BRANCH"
git pull --ff-only origin "$BRANCH"

echo "Running database migrations and rebuilding assets for $DOMAIN..."
cd "$BENCH_DIR"
bench --site "$DOMAIN" migrate
bench build --app hotel_pms --app restaurant_pos --app executive_view
bench restart

echo "GitHub sync complete for https://$DOMAIN."
