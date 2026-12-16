app_name = "hotel_pms"
app_title = "Hotel PMS"
app_publisher = "Hospitality ERP Team"
app_description = "Hotel Property Management System for Frappe/ERPNext"
app_email = "dev@hospitality-erp.local"
app_license = "MIT"

required_apps = ["erpnext"]

fixtures = [
    {"dt": "Role", "filters": [["name", "in", ["Hotel Manager", "Front Desk", "Housekeeping", "Accountant"]]]},
    {"dt": "Workflow", "filters": [["name", "in", ["Reservation Discount Approval", "Commission Settlement Approval"]]]},
    {"dt": "Custom Field", "filters": [["module", "=", "Hotel PMS"]]},
]

scheduler_events = {
    "daily": [
        "hotel_pms.services.id_document_service.purge_expired_id_documents",
    ],
}
