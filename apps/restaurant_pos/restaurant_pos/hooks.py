app_name = "restaurant_pos"
app_title = "Restaurant POS"
app_publisher = "Hospitality ERP Team"
app_description = "Restaurant POS, KOT, and one-way Hotel Room-Order sync"
app_email = "dev@hospitality-erp.local"
app_license = "MIT"

required_apps = ["erpnext"]

fixtures = [
    {
        "dt": "Role",
        "filters": [
            ["name", "in", ["Waiter", "Kitchen Staff", "Restaurant Manager"]]
        ],
    }
]

scheduler_events = {
    "cron": {
        "*/2 * * * *": [
            "restaurant_pos.integrations.hotel_sync.process_pending_outbox"
        ]
    }
}
