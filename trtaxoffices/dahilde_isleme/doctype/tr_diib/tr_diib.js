// Copyright (c) 2026, Framras AS-Izmir and Contributors
// See license.txt

frappe.ui.form.on("TR DIIB", {
	party_type(frm) {
		// A new holder type empties the holder; its name and tax id are filled on save.
		frm.set_value("party", "");
	},
});
