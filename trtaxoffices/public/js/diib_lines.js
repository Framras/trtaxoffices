// Copyright (c) 2026, Framras AS-Izmir and Contributors
// See license.txt

// A line's DİİB: the customer's submitted permits on sales documents, the company's on purchase
// documents, any submitted permit on stock documents (the server checks the same,
// trtaxoffices.dahilde_isleme.lines). Its DİİB line: one of the chosen permit's own lines.
const TRTAX_SALES = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice"];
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

[...TRTAX_SALES, ...TRTAX_PURCHASE, ...TRTAX_STOCK].forEach((doctype) => {
	frappe.ui.form.on(doctype, {
		setup(frm) {
			const table = TRTAX_ITEMS[doctype] || "items";
			frm.set_query("diib", table, (doc) => {
				const [party_type, party] = trtax_diib_holder(doc);
				if (!party_type) return { filters: { docstatus: 1 } };
				return { filters: { docstatus: 1, party_type: party_type, party: party || "" } };
			});
			frm.set_query("diib_line", table, (doc, cdt, cdn) => ({
				query: "trtaxoffices.dahilde_isleme.lines.search_lines",
				filters: { diib: locals[cdt][cdn].diib || "" },
			}));
			if (!TRTAX_SALES.includes(doctype)) return;
			// Permit to permit: our own company's permit and one of its lines.
			frm.set_query("seller_diib", table, (doc) => ({
				filters: { docstatus: 1, party_type: "Company", party: doc.company || "" },
			}));
			frm.set_query("seller_diib_line", table, (doc, cdt, cdn) => ({
				query: "trtaxoffices.dahilde_isleme.lines.search_lines",
				filters: { diib: locals[cdt][cdn].seller_diib || "" },
			}));
		},
	});
});

// The chosen DİİB line gives the line its code and Tanım; the server sets the same on save
// (trtaxoffices.dahilde_isleme.lines.fill_line_codes). Sales lines take the code only from there;
// purchase and stock lines keep a typed code when no line is chosen, and purchase lines keep a
// received e-Fatura's code.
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
	if (!row.diib || !row.diib_line) {
		apply(null);
		return;
	}
	frappe.call({
		method: "trtaxoffices.dahilde_isleme.lines.line_for",
		args: { diib: row.diib, diib_line: row.diib_line },
		callback: (r) => apply(r.message),
	});
}

// Our own permit's line on a sales line gives the seller's line code.
function trtax_seller_diib_line(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const apply = (line) =>
		frappe.model.set_value(cdt, cdn, "gib_seller_diib_line_code", line ? line.line_code : "");
	if (!row.seller_diib || !row.seller_diib_line) {
		apply(null);
		return;
	}
	frappe.call({
		method: "trtaxoffices.dahilde_isleme.lines.line_for",
		args: { diib: row.seller_diib, diib_line: row.seller_diib_line },
		callback: (r) => apply(r.message),
	});
}

["Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item"].forEach((child) => {
	frappe.ui.form.on(child, {
		seller_diib(frm, cdt, cdn) {
			// Another DİİB: its lines are other lines.
			frappe.model.set_value(cdt, cdn, "seller_diib_line", "");
		},
		seller_diib_line: trtax_seller_diib_line,
	});
});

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
	frappe.ui.form.on(child, {
		diib(frm, cdt, cdn) {
			// Another DİİB: its lines are other lines.
			if (locals[cdt][cdn].diib_line) {
				frappe.model.set_value(cdt, cdn, "diib_line", "");
			} else {
				trtax_diib_line(frm, cdt, cdn);
			}
		},
		diib_line: trtax_diib_line,
	});
});
