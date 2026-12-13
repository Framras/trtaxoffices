// Copyright (c) 2026, Framras AS-Izmir and Contributors
// See license.txt

frappe.ui.form.on("TR DIIB", {
	setup(frm) {
		// Only the holder's own addresses.
		frm.set_query("address", () => ({
			query: "frappe.contacts.doctype.address.address.address_query",
			filters: { link_doctype: frm.doc.party_type, link_name: frm.doc.party },
		}));
		// Sektör: a division (2-digit code) of the current NACE version.
		frm.set_query("sektor", () => ({ filters: { level: "Bölüm" } }));
	},
	party_type(frm) {
		// A new holder type empties the holder; its details are filled on save.
		frm.set_value("party", "");
	},
	party(frm) {
		// The new holder's primary address is filled on save unless one is chosen.
		frm.set_value("address", "");
	},
});
