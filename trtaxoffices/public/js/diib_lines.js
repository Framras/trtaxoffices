// Copyright (c) 2026, Framras AS-Izmir and Contributors
// See license.txt

// A line's DİİB: the customer's submitted permits on sales documents, the company's on purchase
// documents (the server checks the same, trtaxoffices.dahilde_isleme.lines).
const TRTAX_PURCHASE = ["Purchase Order", "Purchase Receipt", "Purchase Invoice"];

function trtax_diib_holder(doc) {
	if (TRTAX_PURCHASE.includes(doc.doctype)) {
		return ["Company", doc.company];
	}
	if (doc.doctype === "Quotation") {
		return ["Customer", doc.quotation_to === "Customer" ? doc.party_name : null];
	}
	return ["Customer", doc.customer];
}

[
	"Quotation",
	"Sales Order",
	"Delivery Note",
	"Sales Invoice",
	"Purchase Order",
	"Purchase Receipt",
	"Purchase Invoice",
].forEach((doctype) => {
	frappe.ui.form.on(doctype, {
		setup(frm) {
			frm.set_query("diib", "items", (doc) => {
				const [party_type, party] = trtax_diib_holder(doc);
				return { filters: { docstatus: 1, party_type: party_type, party: party || "" } };
			});
		},
	});
});

// A sales line's DİİB line code is the item's code for the customer (Item → Customer Items), shown
// read-only; the server sets the same on save (trtaxoffices.dahilde_isleme.lines.fill_line_codes).
function trtax_diib_line_code(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const [, customer] = trtax_diib_holder(frm.doc);
	if (!row.item_code || !customer) {
		if (row.gib_diib_line_code) frappe.model.set_value(cdt, cdn, "gib_diib_line_code", "");
		return;
	}
	frappe.call({
		method: "trtaxoffices.dahilde_isleme.lines.line_code_for",
		args: { item_code: row.item_code, customer: customer },
		callback: (r) => {
			if ((r.message || "") !== (row.gib_diib_line_code || "")) {
				frappe.model.set_value(cdt, cdn, "gib_diib_line_code", r.message || "");
			}
		},
	});
}

function trtax_diib_line_codes(frm) {
	(frm.doc.items || []).forEach((row) => trtax_diib_line_code(frm, row.doctype, row.name));
}

[
	["Quotation", "party_name"],
	["Sales Order", "customer"],
	["Delivery Note", "customer"],
	["Sales Invoice", "customer"],
].forEach(([doctype, party_field]) => {
	frappe.ui.form.on(`${doctype} Item`, { item_code: trtax_diib_line_code });
	frappe.ui.form.on(doctype, { [party_field]: trtax_diib_line_codes });
});
