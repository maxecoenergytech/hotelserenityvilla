# Backup & Disaster Recovery Runbook

**Target:** Restore full Hospitality ERP (MariaDB database + private Guest ID files + site config) onto staging or a replacement server.

## 1. Monthly Restore Test (Staging)
1. Verify latest snapshot in offsite storage:
   ```bash
   restic snapshots
   ```
2. Restore the latest snapshot to a temporary directory on staging:
   ```bash
   restic restore latest --target /tmp/restore-test
   ```
3. Restore database and private files onto the staging site:
   ```bash
   bench --site staging.hospitality.local restore \
     /tmp/restore-test/home/frappe/frappe-bench/sites/*/private/backups/*-database.sql.gz \
     --with-private-files /tmp/restore-test/home/frappe/frappe-bench/sites/*/private/backups/*-private-files.tar
   ```
4. Run smoke checks:
   - Log in as Manager, open Hotel Tape Chart, check a Guest ID document thumbnail (confirm view log increments).
   - Open Restaurant POS and Executive Dashboard; verify totals match pre-backup figures.
5. Record test date, duration, and pass/fail in the operations log.

## 2. Production Recovery (Server Failure)
1. Provision replacement Linux host with Docker + UPS + `cloudflared`.
2. Clone repository, copy `.env` from secure offline vault (never from GitHub).
3. Start `infra/docker-compose.yml`, create site, install `erpnext`, `hrms`, `india_compliance`, `hotel_pms`, `restaurant_pos`, `executive_view`.
4. Run `restic restore latest` and `bench --site <site> restore ...` as above.
5. Run `bench --site <site> migrate` and verify `cloudflared` tunnel health.
