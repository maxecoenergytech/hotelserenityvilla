app_name = "executive_view"
app_title = "Executive View"
app_publisher = "Hotel & Restaurant ERP Team"
app_description = "Read-only Executive Dashboard, Daily Activity Reports, and Nightly Snapshots"
app_email = "dev@example.com"
app_license = "MIT"

required_apps = ["frappe", "erpnext", "hrms"]

# Fixtures exported/imported on bench migrate
fixtures = [
    {"dt": "Role", "filters": [["name", "in", ["Owner", "Executive", "HR Manager", "Department Head"]]]},
    {"dt": "Cost Center", "filters": [["name", "in", ["Hotel", "Restaurant"]]]},
]

# Scheduled nightly snapshot generation
scheduler_events = {
    "daily": [
        "executive_view.services.dashboard_service.generate_daily_snapshot"
    ]
}
