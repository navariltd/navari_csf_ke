# Copyright (c) 2026, Navari Ltd and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class eTIMSSalesLedgerEntry(Document):
	def validate(self):
		self.link_related_document()

	def link_related_document(self):
		if self.type == "Credit Note":
			sales_invoice = self.get_credit_note_invoice()
		else:
			sales_invoice = self.get_original_invoice()

		if sales_invoice:
			self.sales_invoice = sales_invoice

		if self.sales_invoice:
			self.company = frappe.db.get_value("Sales Invoice", self.sales_invoice, "company")

	def get_original_invoice(self):
		if not self.reference_number:
			return None
		base_ref = self.reference_number.split("-REV")[0]
		return frappe.db.get_value("Sales Invoice", {"name": base_ref, "is_return": 0})

	def get_credit_note_invoice(self):
		"""A credit note belongs to its return; the original only until the return is known."""
		original = None
		if self.etims_invoice:
			original = frappe.db.get_value(
				"eTIMS Sales Ledger Entry",
				self.etims_invoice,
				"sales_invoice",
				cache=True,
			)

		filters = {"is_return": 1, "docstatus": 1}
		if original:
			filters["return_against"] = original

		return_invoice = None
		if self.reference_number:
			return_invoice = frappe.db.get_value("Sales Invoice", {**filters, "name": self.reference_number})
		if not return_invoice and self.etims_id:
			return_invoice = frappe.db.get_value("Sales Invoice", {**filters, "etims_id": self.etims_id})

		return return_invoice or original or self.get_original_invoice()
