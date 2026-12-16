# Copyright (c) 2024, Navari Ltd and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.query_builder.functions import IfNull


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if filters.get("party_type") == "Customer":
		party_naming_by = frappe.db.get_single_value("Selling Settings", "cust_master_name")
	else:
		party_naming_by = frappe.db.get_single_value("Buying Settings", "supp_master_name")

	filters["naming_series"] = party_naming_by

	validate_filters(filters)
	entries = get_tds_entries(filters)
	doc_info = get_doc_info(entries)

	columns = get_columns(filters)

	res = get_result(filters, entries, doc_info)
	return columns, res


def validate_filters(filters):
	"""Validate if dates are properly set"""
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date must be before To Date"))


def get_result(filters, entries, doc_info):
	party_map = get_party_pan_map(filters.get("party_type"))
	pan = "pan" if frappe.db.has_column(filters.party_type, "pan") else "tax_id"

	out = []
	for entry in entries:
		party_details = party_map.get(entry.party, {})
		if party_details.get("party_type") == "Supplier":
			party_name = "supplier_name"
			party_type = "supplier_type"
		else:
			party_name = "customer_name"
			party_type = "customer_type"

		withholding_doc = doc_info.get((entry.withholding_doctype, entry.withholding_name), {})
		taxable_doc = doc_info.get((entry.taxable_doctype, entry.taxable_name), {})

		row = {
			pan: party_details.get("pan") or party_details.get("tax_id") or entry.tax_id,
			"party": party_details.get("name") or entry.party,
		}

		if filters.naming_series == "Naming Series":
			row["party_name"] = party_details.get(party_name)

		row.update(
			{
				"section_code": entry.tax_withholding_category or "",
				"entity_type": party_details.get(party_type),
				"rate": entry.tax_rate,
				"total_amount": entry.taxable_amount,
				"grand_total": withholding_doc.get("grand_total", 0),
				"base_total": withholding_doc.get("base_total", 0),
				"tax_amount": entry.withholding_amount,
				"transaction_date": entry.withholding_date,
				"transaction_type": entry.withholding_doctype,
				"ref_no": entry.withholding_name,
				"customer_invoice_no": taxable_doc.get("customer_invoice_no", ""),
				"customer_invoice_date": taxable_doc.get("customer_invoice_date", ""),
				"supplier_invoice_no": taxable_doc.get("supplier_invoice_no", ""),
				"supplier_invoice_date": taxable_doc.get("supplier_invoice_date", ""),
			}
		)
		out.append(row)

	out.sort(key=lambda x: x["section_code"])

	return out


def get_party_pan_map(party_type):
	party_map = frappe._dict()

	fields = ["name", "tax_withholding_category"]
	if party_type == "Supplier":
		fields += ["supplier_type", "supplier_name", "tax_id"]
	else:
		fields += ["customer_type", "customer_name", "tax_id"]

	if frappe.db.has_column(party_type, "pan"):
		fields.append("pan")

	party_details = frappe.db.get_all(party_type, fields=fields)

	for party in party_details:
		party.party_type = party_type
		party_map[party.name] = party

	return party_map


def get_columns(filters):
	pan = "pan" if frappe.db.has_column(filters.party_type, "pan") else "tax_id"
	columns = [
		{
			"label": _("Section Code"),
			"options": "Tax Withholding Category",
			"fieldname": "section_code",
			"fieldtype": "Link",
			"width": 90,
		},
		{"label": _(frappe.unscrub(pan)), "fieldname": pan, "fieldtype": "Data", "width": 60},
	]

	if filters.naming_series == "Naming Series":
		columns.append(
			{
				"label": _(filters.party_type + " Name"),
				"fieldname": "party_name",
				"fieldtype": "Data",
				"width": 180,
			}
		)
	else:
		columns.append(
			{
				"label": _(filters.get("party_type")),
				"fieldname": "party",
				"fieldtype": "Dynamic Link",
				"options": "party_type",
				"width": 180,
			}
		)

	columns.extend(
		[
			{"label": _("Entity Type"), "fieldname": "entity_type", "fieldtype": "Data", "width": 100},
		]
	)
	if filters.party_type == "Supplier":
		columns.extend(
			[
				{
					"label": _("Supplier Invoice No"),
					"fieldname": "supplier_invoice_no",
					"fieldtype": "Data",
					"width": 120,
				},
				{
					"label": _("Supplier Invoice Date"),
					"fieldname": "supplier_invoice_date",
					"fieldtype": "Date",
					"width": 120,
				},
			]
		)

	if filters.party_type == "Customer":
		columns.extend(
			[
				{
					"label": _("Customer Invoice No"),
					"fieldname": "customer_invoice_no",
					"fieldtype": "Data",
					"width": 120,
				},
				{
					"label": _("Customer Invoice Date"),
					"fieldname": "customer_invoice_date",
					"fieldtype": "Date",
					"width": 120,
				},
			]
		)

	columns.extend(
		[
			{
				"label": _("TDS Rate %") if filters.get("party_type") == "Supplier" else _("TCS Rate %"),
				"fieldname": "rate",
				"fieldtype": "Percent",
				"width": 60,
			},
			{
				"label": _("Total Amount"),
				"fieldname": "total_amount",
				"fieldtype": "Float",
				"width": 120,
			},
			{
				"label": _("Base Total"),
				"fieldname": "base_total",
				"fieldtype": "Float",
				"width": 120,
			},
			{
				"label": _("TDS Amount") if filters.get("party_type") == "Supplier" else _("TCS Amount"),
				"fieldname": "tax_amount",
				"fieldtype": "Float",
				"width": 120,
			},
			{
				"label": _("Grand Total"),
				"fieldname": "grand_total",
				"fieldtype": "Float",
				"width": 120,
			},
			{"label": _("Transaction Type"), "fieldname": "transaction_type", "width": 130},
			{
				"label": _("Reference No."),
				"fieldname": "ref_no",
				"fieldtype": "Dynamic Link",
				"options": "transaction_type",
				"width": 180,
			},
			{
				"label": _("Date of Transaction"),
				"fieldname": "transaction_date",
				"fieldtype": "Date",
				"width": 100,
			},
		]
	)

	return columns


def get_tds_entries(filters):
	twe = frappe.qb.DocType("Tax Withholding Entry")
	query = (
		frappe.qb.from_(twe)
		.select(
			twe.party,
			twe.tax_id,
			twe.tax_withholding_category,
			twe.tax_rate,
			twe.taxable_amount,
			twe.withholding_amount,
			twe.taxable_doctype,
			twe.taxable_name,
			twe.withholding_doctype,
			twe.withholding_name,
			twe.withholding_date,
		)
		.where(twe.docstatus == 1)
		.where(twe.status != "Duplicate")
		.where(IfNull(twe.withholding_name, "") != "")
		.where(twe.withholding_date >= filters.from_date)
		.where(twe.withholding_date <= filters.to_date)
	)

	if filters.get("company"):
		query = query.where(twe.company == filters.company)
	if filters.get("party_type"):
		query = query.where(twe.party_type == filters.party_type)
	if filters.get("party"):
		query = query.where(twe.party == filters.party)

	return query.run(as_dict=True)


def get_doc_info(entries):
	fields_dict = {
		"Purchase Invoice": [
			"grand_total",
			"base_total",
			"bill_no as supplier_invoice_no",
			"bill_date as supplier_invoice_date",
		],
		"Sales Invoice": [
			"grand_total",
			"base_total",
			"name as customer_invoice_no",
			"posting_date as customer_invoice_date",
		],
		"Payment Entry": [
			"paid_amount_after_tax as grand_total",
			"base_paid_amount as base_total",
		],
		"Journal Entry": ["total_amount as grand_total", "total_amount as base_total"],
	}

	vouchers = {}
	for entry in entries:
		for doctype, name in (
			(entry.withholding_doctype, entry.withholding_name),
			(entry.taxable_doctype, entry.taxable_name),
		):
			if doctype in fields_dict and name:
				vouchers.setdefault(doctype, set()).add(name)

	doc_info = {}
	for doctype, names in vouchers.items():
		for doc in frappe.get_all(
			doctype, filters={"name": ("in", list(names))}, fields=["name", *fields_dict[doctype]]
		):
			doc_info[(doctype, doc.name)] = doc

	return doc_info
