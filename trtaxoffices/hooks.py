# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from . import __version__ as app_version

app_name = "trtaxoffices"
app_title = "Trtaxoffices"
app_publisher = "Framras AS-Izmir"
app_description = "TR Revenue Administration list of tax offices for ErpNext"
app_icon = "octicon octicon-file-directory"
app_color = "grey"
app_email = "bilgi@framras.com.tr"
app_license = "MIT"

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/trtaxoffices/css/trtaxoffices.css"
# app_include_js = "/assets/trtaxoffices/js/trtaxoffices.js"

# include js, css files in header of web template
# web_include_css = "/assets/trtaxoffices/css/trtaxoffices.css"
# web_include_js = "/assets/trtaxoffices/js/trtaxoffices.js"

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
#	"Role": "home_page"
# }

# Website user home page (by function)
# get_website_user_home_page = "trtaxoffices.utils.get_home_page"

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Installation
# ------------

# before_install = "trtaxoffices.install.before_install"
# after_install = "trtaxoffices.install.after_install"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "trtaxoffices.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
#	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"trtaxoffices.tasks.all"
# 	],
# 	"daily": [
# 		"trtaxoffices.tasks.daily"
# 	],
# 	"hourly": [
# 		"trtaxoffices.tasks.hourly"
# 	],
# 	"weekly": [
# 		"trtaxoffices.tasks.weekly"
# 	]
# 	"monthly": [
# 		"trtaxoffices.tasks.monthly"
# 	]
# }

# Testing
# -------

# before_tests = "trtaxoffices.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "trtaxoffices.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "trtaxoffices.task.get_dashboard_data"
# }

# Fixtures
# ---------------

# Tax offices are not fixtures: Frappe would import them over the users' "Disabled" on every
# migrate. trtaxoffices.tax_offices.sync adds and closes them, and leaves what users set.
after_install = ["trtaxoffices.tax_offices.sync", "trtaxoffices.nace.sync.enqueue"]
after_migrate = ["trtaxoffices.tax_offices.sync", "trtaxoffices.nace.sync.enqueue"]

# The user manual (www/kilavuz), from ERPNext's Help menu.
standard_help_items = [
    {"item_label": "DİİB ve NACE Kılavuzu", "item_type": "Route", "route": "/kilavuz/diib", "is_standard": 1},
]

# Forms offer only offices neither the user nor GİB closed.
standard_queries = {"TR Tax Offices": "trtaxoffices.tax_offices.search", "TR NACE": "trtaxoffices.nace.sync.search"}

# Connections of a company's permits (TR DIIB): see dahilde_isleme/dashboards.py.
override_doctype_dashboards = {"Company": "trtaxoffices.dahilde_isleme.dashboards.company"}

# DİİB on sales and purchase lines, and the line code from the item's Customer Items: see
# dahilde_isleme/lines.py.
_DIIB_DOCTYPES = (
    "Quotation",
    "Sales Order",
    "Delivery Note",
    "Sales Invoice",
    "Purchase Order",
    "Purchase Receipt",
    "Purchase Invoice",
    "Stock Entry",
    "Material Request",
    "Pick List",
)
doctype_js = {doctype: "public/js/diib_lines.js" for doctype in _DIIB_DOCTYPES}
doc_events = {
    doctype: {
        "validate": [
            "trtaxoffices.dahilde_isleme.lines.fill_line_codes",
            "trtaxoffices.dahilde_isleme.lines.validate_lines",
        ]
    }
    for doctype in _DIIB_DOCTYPES
}