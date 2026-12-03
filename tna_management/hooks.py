app_name = "tna_management"
app_title = "TNA Management"
app_publisher = "Auriga IT"
app_description = "Time & Action (TNA) planning and tracking for manufacturing on ERPNext"
app_email = "ronak@aurigait.com"
app_license = "mit"

required_apps = ["erpnext"]

add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/tna_management/images/tna-management.svg",
		"title": app_title,
		"route": "/app/tna-management",
		"has_permission": "tna_management.utils.has_app_permission",
	}
]

# Desk
# ----
app_include_js = "tna_management.bundle.js"
app_include_css = "tna_management.bundle.css"

boot_session = "tna_management.boot.boot_session"

# Installation
# ------------
after_install = "tna_management.setup.install.after_install"
after_migrate = "tna_management.setup.install.after_migrate"
before_uninstall = "tna_management.setup.install.before_uninstall"

# Document Events
# ---------------
# One generic handler for every doctype. It returns immediately unless the doctype
# is listed under Plan Sources or Progress From Documents in TNA Settings.
doc_events = {
	"Item": {"on_update": "tna_management.item_images.on_item_update"},
	"*": {
		"on_update": "tna_management.events.handle",
		"on_submit": "tna_management.events.handle",
		"before_cancel": "tna_management.events.handle",
		"on_cancel": "tna_management.events.handle",
		"on_trash": "tna_management.events.handle",
		"on_update_after_submit": "tna_management.events.handle",
	}
}

# Permissions
# -----------
has_permission = {
	"TNA Plan Activity": "tna_management.permissions.activity_has_permission",
}
permission_query_conditions = {
	"TNA Plan": "tna_management.permissions.plan_query_conditions",
	"TNA Plan Activity": "tna_management.permissions.activity_query_conditions",
}

# Scheduled Tasks
# ---------------
scheduler_events = {
	"daily": [
		"tna_management.tna_management.doctype.tna_plan_activity.tna_plan_activity.run_all_custom_handlers",
		"tna_management.notifications.daily",
	],
	"hourly": [
		"tna_management.notifications.hourly",
	],
}

# Extension points for other apps
# -------------------------------
# tna_completion_handlers = ["my_app.tna.check_activity"]
#   Each handler receives a TNA Plan Activity doc and returns None or a dict with
#   any of: status, actual_start, actual_end, progress, remarks.

# Testing
# -------
before_tests = "tna_management.tests.utils.before_tests"
