// Copyright (c) 2026, Framras AS-Izmir and Contributors
// See license.txt

frappe.ui.form.on("TR DIIB Line", {
	setup(frm) {
		// A line is added to a permit not yet cancelled.
		frm.set_query("diib", () => ({ filters: { docstatus: ["<", 2] } }));
	},
});
