#!/usr/bin/env bash
set -euo pipefail

# Native Ubuntu 22.04/24.04 VPS setup (NO Docker) using official Frappe Bench CLI.
# Client PCs, tablets, and phones connect via browser to https://$DOMAIN.

DOMAIN="${DOMAIN:?Set DOMAIN (e.g. portal.yourhotel.com)}"
GITHUB_REPO="${GITHUB_REPO:?Set GITHUB_REPO (e.g. https://github.com/yourorg/hospitality-erp.git)}"
BENCH_DIR="${BENCH_DIR:-/home/frappe/frappe-bench}"
DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:?Set DB_ROOT_PASSWORD}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:?Set ADMIN_PASSWORD}"

echo "[1/5] Installing system packages (MariaDB, Redis, Python, Node, Nginx, Supervisor)..."
sudo apt-get update -y
sudo apt-get install -y git python3-dev python3-pip python3-venv mariadb-server redis-server \
  nginx supervisor certbot python3-certbot-nginx wkhtmltopdf curl

echo "[2/5] Installing frappe-bench CLI..."
pip3 install --user frappe-bench

echo "[3/5] Initializing bench (version-15) and creating site $DOMAIN..."
bench init --frappe-branch version-15 "$BENCH_DIR"
cd "$BENCH_DIR"
bench get-app --branch version-15 erpnext
bench get-app --branch version-15 hrms
bench get-app --branch version-15 india_compliance

bench new-site "$DOMAIN" \
  --mariadb-root-password "$DB_ROOT_PASSWORD" \
  --admin-password "$ADMIN_PASSWORD" \
  --install-app erpnext

bench --site "$DOMAIN" install-app hrms
bench --site "$DOMAIN" install-app india_compliance

echo "[4/5] Cloning custom apps from GitHub ($GITHUB_REPO)..."
mkdir -p "$BENCH_DIR/custom-repo"
git clone "$GITHUB_REPO" "$BENCH_DIR/custom-repo"
for app in hotel_pms restaurant_pos executive_view; do
  "$BENCH_DIR/env/bin/pip" install -e "$BENCH_DIR/custom-repo/apps/$app"
  bench --site "$DOMAIN" install-app "$app"
done
bench --site "$DOMAIN" migrate

echo "[5/5] Configuring Nginx + HTTPS SSL for $DOMAIN..."
sudo bench setup production "$(whoami)" --yes
bench setup nginx --yes
sudo systemctl reload nginx
sudo certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "admin@${DOMAIN}" || true

echo "Deployment complete. Open https://$DOMAIN from any browser."
