app_name = "tna_planner"
app_title = "TNA Planner"
app_publisher = "Auriga IT"
app_description = "Time & Action (TNA) planning and tracking for manufacturing on ERPNext"
app_email = "ronak@aurigait.com"
app_license = "mit"

required_apps = ["erpnext"]

add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/tna_planner/images/tna-planner.svg",
		"title": app_title,
		"route": "/app/tna-planner",
		"has_permission": "tna_planner.utils.has_app_permission",
	}
]

# Desk
# ----
app_include_js = "tna_planner.bundle.js"
app_include_css = "tna_planner.bundle.css"

boot_session = "tna_planner.boot.boot_session"

# Installation
# ------------
after_install = "tna_planner.setup.install.after_install"
after_migrate = "tna_planner.setup.install.after_migrate"
before_uninstall = "tna_planner.setup.install.before_uninstall"

# Document Events
# ---------------
# One generic handler for every doctype. It returns immediately unless the doctype
# is listed under Plan Sources or Progress From Documents in TNA Settings.
doc_events = {
	"*": {
		"on_update": "tna_planner.events.handle",
		"on_submit": "tna_planner.events.handle",
		"before_cancel": "tna_planner.events.handle",
		"on_cancel": "tna_planner.events.handle",
		"on_trash": "tna_planner.events.handle",
		"on_update_after_submit": "tna_planner.events.handle",
	}
}

# Permissions
# -----------
has_permission = {
	"TNA Plan Activity": "tna_planner.permissions.activity_has_permission",
}
permission_query_conditions = {
	"TNA Plan": "tna_planner.permissions.plan_query_conditions",
	"TNA Plan Activity": "tna_planner.permissions.activity_query_conditions",
}

# Scheduled Tasks
# ---------------
scheduler_events = {
	"daily": [
		"tna_planner.tna_planner.doctype.tna_plan_activity.tna_plan_activity.run_all_custom_handlers",
		"tna_planner.notifications.daily",
	],
	"hourly": [
		"tna_planner.notifications.hourly",
	],
}

# Extension points for other apps
# -------------------------------
# tna_completion_handlers = ["my_app.tna.check_activity"]
#   Each handler receives a TNA Plan Activity doc and returns None or a dict with
#   any of: status, actual_start, actual_end, progress, remarks.

# Testing
# -------
before_tests = "tna_planner.tests.utils.before_tests"
