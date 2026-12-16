#!/usr/bin/env bash
set -euo pipefail

# Bootstrap a fresh ERPNext version-15 staging site with all custom apps.
# Run on a host with Docker + Docker Compose after copying .env.example to .env.

SITE_NAME="${SITE_NAME:-hospitality.local}"
DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:?Set DB_ROOT_PASSWORD in .env}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:?Set ADMIN_PASSWORD in .env}"

echo "Starting containers..."
docker compose -f infra/docker-compose.yml up -d mariadb redis-cache redis-queue frappe-web

echo "Waiting for MariaDB..."
sleep 10

echo "Creating Frappe site: $SITE_NAME"
docker compose -f infra/docker-compose.yml exec -T frappe-web \
  bench new-site "$SITE_NAME" \
  --mariadb-root-password "$DB_ROOT_PASSWORD" \
  --admin-password "$ADMIN_PASSWORD" \
  --install-app erpnext

echo "Fetching and installing hrms + india_compliance..."
docker compose -f infra/docker-compose.yml exec -T frappe-web bash -lc "
  bench get-app --branch version-15 hrms &&
  bench get-app --branch version-15 india_compliance &&
  bench --site $SITE_NAME install-app hrms &&
  bench --site $SITE_NAME install-app india_compliance
"

echo "Linking and installing custom apps (hotel_pms, restaurant_pos, executive_view)..."
docker compose -f infra/docker-compose.yml exec -T frappe-web bash -lc "
  for app in hotel_pms restaurant_pos executive_view; do
    pip install -e /home/frappe/frappe-bench/custom-apps/\$app
    bench --site $SITE_NAME install-app \$app
  done
  bench --site $SITE_NAME migrate
"

echo "Staging site $SITE_NAME is ready."
