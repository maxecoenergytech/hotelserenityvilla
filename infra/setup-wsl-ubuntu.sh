#!/usr/bin/env bash
set -euo pipefail

# Native WSL Ubuntu setup (NO Docker) for local & LAN multi-user testing.
# Run inside WSL Ubuntu: bash infra/setup-wsl-ubuntu.sh

SITE_NAME="${SITE_NAME:-hotelserenityvilla.local}"
BENCH_DIR="${BENCH_DIR:-$HOME/frappe-bench}"
REPO_PATH="${REPO_PATH:-/mnt/c/Users/ramat/OneDrive/Desktop/OpenAI/Hotel_claude}"
DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:-serenity_db_root}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-serenity_admin}"

echo "[1/5] Installing MariaDB, Redis, Node.js, and Frappe build dependencies (enter sudo password if prompted)..."
sudo apt-get update -y
sudo apt-get install -y git python3-dev python3-pip python3-venv mariadb-server redis-server \
  libmariadb-dev libffi-dev libssl-dev xvfb libfontconfig wkhtmltopdf curl

if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi
sudo npm install -g yarn

echo "[2/5] Starting MariaDB and Redis services..."
sudo systemctl enable --now mariadb redis-server

echo "[3/5] Installing frappe-bench CLI..."
pip3 install --user --break-system-packages frappe-bench
export PATH="$HOME/.local/bin:$PATH"

echo "[4/5] Initializing Frappe Bench (version-15) and installing ERPNext + custom apps..."
if [ ! -d "$BENCH_DIR" ]; then
  bench init --frappe-branch version-15 --skip-redis-config-generation "$BENCH_DIR"
fi
cd "$BENCH_DIR"
[ -d apps/erpnext ] || bench get-app --branch version-15 erpnext
[ -d apps/hrms ] || bench get-app --branch version-15 hrms

if [ ! -d "sites/$SITE_NAME" ]; then
  bench new-site "$SITE_NAME" \
    --mariadb-root-password "$DB_ROOT_PASSWORD" \
    --admin-password "$ADMIN_PASSWORD" \
    --install-app erpnext
  bench --site "$SITE_NAME" install-app hrms
fi

for app in hotel_pms restaurant_pos executive_view; do
  "$BENCH_DIR/env/bin/pip" install -e "$REPO_PATH/apps/$app"
  bench --site "$SITE_NAME" install-app "$app" || true
done
bench --site "$SITE_NAME" migrate

echo "[5/5] Setup complete! Start the multi-user LAN server with:"
echo "  cd $BENCH_DIR && bench --site $SITE_NAME serve --port 8000"
