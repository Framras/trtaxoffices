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
