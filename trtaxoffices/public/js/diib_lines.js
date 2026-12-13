// Copyright (c) 2026, Framras AS-Izmir and Contributors
// See license.txt

// A line's DİİB: the customer's submitted permits on sales documents, the company's on purchase
// documents, any submitted permit on stock documents (the server checks the same,
// trtaxoffices.dahilde_isleme.lines).
const TRTAX_PURCHASE = ["Purchase Order", "Purchase Receipt", "Purchase Invoice"];
const TRTAX_STOCK = ["Stock Entry", "Material Request", "Pick List"];
const TRTAX_ITEMS = { "Pick List": "locations" };

function trtax_diib_holder(doc) {
	if (TRTAX_STOCK.includes(doc.doctype)) {
		return [null, null];
	}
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
	...TRTAX_STOCK,
].forEach((doctype) => {
	frappe.ui.form.on(doctype, {
		setup(frm) {
			frm.set_query("diib", TRTAX_ITEMS[doctype] || "items", (doc) => {
				const [party_type, party] = trtax_diib_holder(doc);
				if (!party_type) return { filters: { docstatus: 1 } };
				return { filters: { docstatus: 1, party_type: party_type, party: party || "" } };
			});
		},
	});
});

// A line that names a DİİB gets the code and Tanım of the DİİB's line for its item; the server sets
// the same on save (trtaxoffices.dahilde_isleme.lines.fill_line_codes). Sales lines take the code
// only from there; purchase and stock lines keep a typed code when the DİİB does not list the item,
// and purchase lines keep a received e-Fatura's code.
const TRTAX_SALES = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice"];

function trtax_diib_line(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const apply = (line) => {
		frappe.model.set_value(cdt, cdn, "diib_tanim", line ? line.tanim : "");
		if (TRTAX_SALES.includes(frm.doc.doctype)) {
			frappe.model.set_value(cdt, cdn, "gib_diib_line_code", line ? line.line_code : "");
		} else if (line && !row.gib_diib_line_code_fixed) {
			frappe.model.set_value(cdt, cdn, "gib_diib_line_code", line.line_code);
		}
	};
	if (!row.diib || !row.item_code) {
		apply(null);
		return;
	}
	frappe.call({
		method: "trtaxoffices.dahilde_isleme.lines.line_for",
		args: { diib: row.diib, item_code: row.item_code },
		callback: (r) => apply(r.message),
	});
}

[
	"Quotation Item",
	"Sales Order Item",
	"Delivery Note Item",
	"Sales Invoice Item",
	"Purchase Order Item",
	"Purchase Receipt Item",
	"Purchase Invoice Item",
	"Stock Entry Detail",
	"Material Request Item",
	"Pick List Item",
].forEach((child) => {
	frappe.ui.form.on(child, { diib: trtax_diib_line, item_code: trtax_diib_line });
});
