# Copyright 2015-2017 Chafique Delli <chafique.delli@akretion.com>
# Copyright 2020 Tecnativa - David Vidal
# Copyright 2020 Tecnativa - Pedro M. Baeza
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAccountInvoiceInterCompanyBase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.account_obj = cls.env["account.account"]
        cls.account_move_obj = cls.env["account.move"]

        cls.company_a = cls.env["res.company"].create(
            {
                "name": "Company A",
                "invoice_auto_validation": True,
                "intercompany_invoicing": True,
            }
        )
        cls.partner_company_a = cls.env["res.partner"].create(
            {"name": cls.company_a.name, "is_company": True}
        )
        cls.company_a.partner_id = cls.partner_company_a
        cls.company_b = cls.env["res.company"].create(
            {
                "name": "Company B",
                "invoice_auto_validation": True,
                "intercompany_invoicing": True,
            }
        )
        cls.partner_company_b = cls.env["res.partner"].create(
            {"name": cls.company_b.name, "is_company": True}
        )
        cls.child_partner_company_b = cls.env["res.partner"].create(
            {
                "name": "Child, Company B",
                "is_company": False,
                "company_id": False,
                "parent_id": cls.partner_company_b.id,
            }
        )
        cls.company_b.partner_id = cls.partner_company_b
        cls.user_company_a = cls.env["res.users"].create(
            {
                "name": "User A",
                "login": "usera",
                "company_type": "person",
                "email": "usera@yourcompany.com",
                "password": "usera_p4S$word",
                "company_id": cls.company_a.id,
                "company_ids": [(6, 0, [cls.company_a.id])],
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_partner_manager").id,
                            cls.env.ref("account.group_account_manager").id,
                            cls.env.ref("account.group_account_readonly").id,
                        ],
                    )
                ],
            }
        )
        cls.user_company_b = cls.env["res.users"].create(
            {
                "name": "User B",
                "login": "userb",
                "company_type": "person",
                "email": "userb@yourcompany.com",
                "password": "userb_p4S$word",
                "company_id": cls.company_b.id,
                "company_ids": [(6, 0, [cls.company_b.id])],
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_partner_manager").id,
                            cls.env.ref("account.group_account_manager").id,
                        ],
                    )
                ],
            }
        )

        cls.a_sale_company_a = cls.account_obj.create(
            {
                "code": "X2001.A",
                "name": "Product Sales - (company A)",
                "account_type": "income_other",
                "company_ids": [Command.link(cls.company_a.id)],
            }
        )
        cls.a_expense_company_a = cls.account_obj.create(
            {
                "code": "X2110.A",
                "name": "Expenses - (company A)",
                "account_type": "income_other",
                "company_ids": [Command.link(cls.company_a.id)],
            }
        )
        cls.a_bank_company_a = cls.account_obj.create(
            {
                "code": "512001.A",
                "name": "Bank - (company A)",
                "account_type": "asset_cash",
                "company_ids": [Command.link(cls.company_a.id)],
            }
        )
        cls.a_recv_company_b = cls.account_obj.create(
            {
                "code": "X11002.B",
                "name": "Debtors - (company B)",
                "account_type": "asset_receivable",
                "reconcile": "True",
                "company_ids": [Command.link(cls.company_b.id)],
            }
        )
        cls.a_pay_company_b = cls.account_obj.create(
            {
                "code": "X1111.B",
                "name": "Creditors - (company B)",
                "account_type": "liability_payable",
                "reconcile": "True",
                "company_ids": [Command.link(cls.company_b.id)],
            }
        )
        cls.a_sale_company_b = cls.account_obj.create(
            {
                "code": "X2001.B",
                "name": "Product Sales - (company B)",
                "account_type": "income_other",
                "company_ids": [Command.link(cls.company_b.id)],
            }
        )
        cls.a_expense_company_b = cls.account_obj.create(
            {
                "code": "X2110.B",
                "name": "Expenses - (company B)",
                "account_type": "expense",
                "company_ids": [Command.link(cls.company_b.id)],
            }
        )
        cls.a_bank_company_b = cls.account_obj.create(
            {
                "code": "512001.B",
                "name": "Bank - (company B)",
                "account_type": "asset_cash",
                "company_ids": [Command.link(cls.company_b.id)],
            }
        )

        cls.sales_journal_company_a = cls.env["account.journal"].create(
            {
                "name": "Sales Journal - (Company A)",
                "code": "SAJ-A",
                "type": "sale",
                "default_account_id": cls.a_sale_company_a.id,
                "company_id": cls.company_a.id,
            }
        )
        cls.sales_journal_company_b = cls.env["account.journal"].create(
            {
                "name": "Sales Journal - (Company B)",
                "code": "SAJ-A",
                "type": "sale",
                "default_account_id": cls.a_sale_company_b.id,
                "company_id": cls.company_b.id,
            }
        )

        cls.bank_journal_company_a = cls.env["account.journal"].create(
            {
                "name": "Bank Journal - (Company A)",
                "code": "BNK-A",
                "type": "bank",
                "default_account_id": cls.a_sale_company_a.id,
                "company_id": cls.company_a.id,
            }
        )
        cls.misc_journal_company_a = cls.env["account.journal"].create(
            {
                "name": "Miscellaneous Operations - (Company A)",
                "code": "MISC-A",
                "type": "general",
                "company_id": cls.company_a.id,
            }
        )
        cls.purchases_journal_company_a = cls.env["account.journal"].create(
            {
                "name": "Purchases Journal - (Company A)",
                "code": "EXJ-B",
                "type": "purchase",
                "default_account_id": cls.a_expense_company_a.id,
                "company_id": cls.company_a.id,
            }
        )
        cls.purchases_journal_company_b = cls.env["account.journal"].create(
            {
                "name": "Purchases Journal - (Company B)",
                "code": "EXJ-B",
                "type": "purchase",
                "default_account_id": cls.a_expense_company_b.id,
                "company_id": cls.company_b.id,
            }
        )
        cls.bank_journal_company_b = cls.env["account.journal"].create(
            {
                "name": "Bank Journal - (Company B)",
                "code": "BNK-B",
                "type": "bank",
                "default_account_id": cls.a_sale_company_b.id,
                "company_id": cls.company_b.id,
            }
        )
        cls.misc_journal_company_b = cls.env["account.journal"].create(
            {
                "name": "Miscellaneous Operations - (Company B)",
                "code": "MISC-B",
                "type": "general",
                "company_id": cls.company_b.id,
            }
        )
        cls.product_consultant_multi_company = cls.env.ref(
            "account_invoice_inter_company.product_consultant_multi_company"
        )
        # if product_multi_company is installed
        if "company_ids" in cls.env["product.template"]._fields:
            # We have to do that because the default method added a company
            cls.product_consultant_multi_company.company_ids = False

        cls.a_recv_company_a = cls.account_obj.create(
            {
                "code": "X11002.A",
                "name": "Debtors - (company A)",
                "account_type": "asset_receivable",
                "reconcile": "True",
                "company_ids": [Command.link(cls.company_a.id)],
            }
        )
        cls.a_pay_company_a = cls.account_obj.create(
            {
                "code": "X1111.A",
                "name": "Creditors - (company A)",
                "account_type": "liability_payable",
                "reconcile": "True",
                "company_ids": [Command.link(cls.company_a.id)],
            }
        )

        cls.partner_company_a.property_account_receivable_id = cls.a_recv_company_a.id
        cls.partner_company_a.property_account_payable_id = cls.a_pay_company_a.id

        cls.partner_company_b.with_user(
            cls.user_company_a.id
        ).property_account_receivable_id = cls.a_recv_company_a.id
        cls.partner_company_b.with_user(
            cls.user_company_a.id
        ).property_account_payable_id = cls.a_pay_company_a.id
        cls.partner_company_b.with_user(
            cls.user_company_b.id
        ).property_account_receivable_id = cls.a_recv_company_b.id
        cls.partner_company_b.with_user(
            cls.user_company_b.id
        ).property_account_payable_id = cls.a_pay_company_b.id

        cls.invoice_company_a = Form(
            cls.account_move_obj.with_user(cls.user_company_a.id).with_context(
                default_move_type="out_invoice",
            )
        )
        cls.invoice_company_a.partner_id = cls.partner_company_b
        cls.invoice_company_a.journal_id = cls.sales_journal_company_a
        cls.invoice_company_a.payment_reference = "Test Payment Ref"

        with cls.invoice_company_a.invoice_line_ids.new() as line_form:
            line_form.product_id = cls.product_consultant_multi_company
            line_form.quantity = 1
            line_form.product_uom_id = cls.env.ref("uom.product_uom_hour")
            line_form.account_id = cls.a_sale_company_a
            line_form.name = "Service Multi Company test"
            line_form.price_unit = 450.0
        cls.invoice_company_a = cls.invoice_company_a.save()
        cls.invoice_line_a = cls.invoice_company_a.invoice_line_ids[0]

        cls.company_a.invoice_auto_validation = True

        cls.product_a = cls.invoice_line_a.product_id
        cls.product_a.with_user(
            cls.user_company_b.id
        ).sudo().property_account_expense_id = cls.a_expense_company_b.id
        tax_group_a = cls.env["account.tax.group"].create(
            {"name": "Tax Group A", "company_id": cls.company_a.id}
        )
        tax_group_b = cls.env["account.tax.group"].create(
            {"name": "Tax Group B", "company_id": cls.company_b.id}
        )
        cls.tax_company_a = cls.env["account.tax"].create(
            {
                "name": "Tax Company A",
                "amount_type": "percent",
                "amount": 10.0,
                "price_include_override": "tax_excluded",
                "company_id": cls.company_a.id,
                "type_tax_use": "sale",
                "tax_group_id": tax_group_a.id,
                "country_id": cls.env.ref("base.es").id,
            }
        )
        cls.tax_company_b = cls.env["account.tax"].create(
            {
                "name": "Tax Company B",
                "amount_type": "percent",
                "amount": 10.0,
                "price_include_override": "tax_included",
                "company_id": cls.company_b.id,
                "type_tax_use": "purchase",
                "tax_group_id": tax_group_b.id,
                "country_id": cls.env.ref("base.es").id,
            }
        )


class TestAccountInvoiceInterCompany(TestAccountInvoiceInterCompanyBase):
    def test01_user(self):
        # Check user of company B (company of destination)
        # with which we check the intercompany product
        self.assertNotEqual(self.user_company_b.id, 1)
        orig_invoice = self.invoice_company_a
        dest_company = orig_invoice._find_company_from_invoice_partner()
        self.assertEqual(self.user_company_b.company_id, dest_company)
        self.assertIn(
            self.user_company_b.id,
            self.env.ref("account.group_account_invoice").users.ids,
        )

    def test02_product(self):
        # Check product is intercompany
        for line in self.invoice_company_a.invoice_line_ids:
            self.assertFalse(line.product_id.company_id)

    def test03_confirm_invoice_and_cancel(self):
        # ensure the catalog is shared
        self.env.ref("product.product_comp_rule").write({"active": False})
        # Make sure there are no taxes in target company for the used product
        self.product_a.with_user(
            self.user_company_b.id
        ).sudo().supplier_taxes_id = False
        # Confirm the invoice for company A
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        # Check destination invoice created in company B
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertNotEqual(invoices, False)
        self.assertEqual(len(invoices), 1)
        self.assertEqual(invoices[0].state, "posted")
        self.assertEqual(
            invoices[0].partner_id,
            self.invoice_company_a.company_id.partner_id,
        )
        self.assertEqual(
            invoices[0].company_id.partner_id,
            self.invoice_company_a.partner_id,
        )
        self.assertEqual(
            invoices[0].payment_reference, self.invoice_company_a.payment_reference
        )
        self.assertEqual(
            len(invoices[0].invoice_line_ids),
            len(self.invoice_company_a.invoice_line_ids),
        )
        invoice_line = invoices[0].invoice_line_ids[0]
        self.assertEqual(
            invoice_line.product_id,
            self.invoice_company_a.invoice_line_ids[0].product_id,
        )
        self.assertEqual(
            invoice_line.product_uom_id,
            self.invoice_company_a.invoice_line_ids[0].product_uom_id,
        )
        self.assertEqual(invoice_line.name, "Service Multi Company test")
        # Cancel the invoice for company A
        invoice_origin = (
            f"{self.invoice_company_a.company_id.name} - "
            f"Canceled Invoice: {self.invoice_company_a.name}"
        )
        self.invoice_company_a.with_user(self.user_company_a.id).button_cancel()
        # Check invoices after to cancel invoice for company A
        self.assertEqual(self.invoice_company_a.state, "cancel")
        self.assertEqual(invoices[0].state, "cancel")
        self.assertEqual(invoices[0].invoice_origin, invoice_origin)
        # Check if keep the invoice number
        invoice_number = self.invoice_company_a.name
        self.invoice_company_a.with_user(self.user_company_a.id).button_draft()
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        self.assertEqual(self.invoice_company_a.name, invoice_number)
        # When the destination invoice is posted we can't modify the origin either
        with self.assertRaises(UserError):
            self.invoice_company_a.with_context(breakpoint=True).button_draft()
        # Check that we can't modify the destination invoice
        dest_invoice = self.account_move_obj.search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        dest_invoice.button_draft()
        with self.assertRaises(UserError):
            move_form = Form(dest_invoice)
            with move_form.invoice_line_ids.edit(0) as line_form:
                line_form.price_unit = 33.3
            move_form.save()
        # Check that we can modify it after we disable the setting
        dest_invoice.company_id.intercompany_invoice_lock = False
        move_form = Form(dest_invoice)
        with move_form.invoice_line_ids.edit(0) as line_form:
            line_form.price_unit = 33.3
        move_form.save()

    def _get_visible_intercompany_fields(self, invoice):
        form = Form(invoice)
        return {
            field_name
            for field_name in (
                "auto_invoice_id",
                "related_bill_company_id",
                "related_bill_name",
                "related_bill_id",
            )
            if not form._get_modifier(field_name, "invisible")
        }

    def test_related_bill_absent(self):
        invoice = self.invoice_company_a.with_user(self.user_company_a)
        self.assertFalse(invoice.related_bill_name)
        self.assertFalse(invoice.related_bill_company_id)
        self.assertFalse(invoice.related_bill_id)
        self.assertEqual(self._get_visible_intercompany_fields(invoice), set())

    def test_related_bill_company_not_selected(self):
        self.user_company_a.company_ids += self.company_b
        invoice = self.invoice_company_a.with_user(self.user_company_a).with_context(
            allowed_company_ids=self.company_a.ids
        )
        self.assertFalse(invoice.related_bill_name)
        invoice.action_post()
        bill = invoice.sudo().related_bill_ids
        self.assertEqual(bill.company_id, self.company_b)
        self.assertEqual(invoice.related_bill_name, bill.display_name)
        self.env.flush_all()
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            bill.sudo(False).check_access("read")
        self.assertEqual(invoice.related_bill_name, bill.display_name)
        self.assertEqual(invoice.related_bill_company_id, self.company_b)
        self.assertFalse(invoice.related_bill_id)
        self.assertEqual(
            self._get_visible_intercompany_fields(invoice),
            {"related_bill_company_id", "related_bill_name"},
        )
        invoice = invoice.with_context(
            allowed_company_ids=(self.company_a + self.company_b).ids
        )
        self.assertEqual(invoice.related_bill_id, bill)
        self.assertEqual(
            self._get_visible_intercompany_fields(invoice),
            {"related_bill_company_id", "related_bill_id"},
        )

    def test_related_bill_several_bills(self):
        bill = self._confirm_invoice_with_product()
        bill.sudo().copy({"auto_invoice_id": self.invoice_company_a.id})
        invoice = self.invoice_company_a.sudo()
        self.assertEqual(len(invoice.related_bill_ids), 2)
        self.assertEqual(invoice.related_bill_id, invoice.related_bill_ids[0])

    def test_source_invoice_visible_on_generated_bill(self):
        bill = self._confirm_invoice_with_product()
        self.assertEqual(bill.auto_invoice_id, self.invoice_company_a)
        self.assertEqual(
            self._get_visible_intercompany_fields(bill), {"auto_invoice_id"}
        )

    def test_source_invoice_accessible_when_company_selected(self):
        self.user_company_b.company_ids += self.company_a
        bill = self._confirm_invoice_with_product()
        bill = bill.with_context(allowed_company_ids=self.company_b.ids)
        self.assertFalse(bill.auto_invoice_accessible)
        bill = bill.with_context(
            allowed_company_ids=(self.company_b + self.company_a).ids
        )
        self.assertTrue(bill.auto_invoice_accessible)
        invoice = self.invoice_company_a.copy()
        self.assertFalse(invoice.auto_invoice_accessible)
        invoice.auto_invoice_id = self.invoice_company_a
        self.assertTrue(invoice.auto_invoice_accessible)

    def test_check_dest_journal_company_branch(self):
        """The destination journal may be defined on the parent company while
        the destination company is one of its branches. It must still be found
        through the company hierarchy (parent_of), otherwise the intercompany
        invoice creation would wrongly fail with a missing journal error.
        """
        # company_b is the parent; its purchase journal is
        # self.purchases_journal_company_b
        branch_company_b = self.env["res.company"].create(
            {
                "name": "Company B Branch",
                "parent_id": self.company_b.id,
                "intercompany_invoicing": True,
            }
        )
        # No purchase journal is defined directly on the branch
        self.assertFalse(
            self.env["account.journal"].search(
                [
                    ("company_id", "=", branch_company_b.id),
                    ("type", "=", "purchase"),
                ]
            )
        )
        # The origin is an out_invoice, so the destination journal type is
        # "purchase". As in the real flow (sudo + destination company context),
        # the check must not raise: it finds the parent company's journal.
        self.invoice_company_a.sudo().with_company(
            branch_company_b.id
        )._check_dest_journal(branch_company_b)

    def test_confirm_invoice_with_child_partner(self):
        # ensure the catalog is shared
        self.env.ref("product.product_comp_rule").write({"active": False})
        # When a contact of the company is defined as partner,
        # it also must trigger the intercompany workflow
        self.invoice_company_a.write({"partner_id": self.child_partner_company_b.id})
        # Confirm the invoice for company A
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        # Check destination invoice created in company B
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertEqual(len(invoices), 1)

    def test_confirm_invoice_with_native_product_rule_and_shared_product(self):
        """With native security rule, products with access in both companies
        must be present in parent and child invoices.
        """
        # ensure the catalog is shared even if product is in other company
        self.env.ref("product.product_comp_rule").write({"active": True})
        # Product is set to a specific company
        self.product_a.sudo().write({"company_id": False})
        # If product_multi_company is installed
        if "company_ids" in dir(self.product_a):
            self.product_a.sudo().write({"company_ids": [(5, 0, 0)]})
        invoices = self._confirm_invoice_with_product()
        self.assertEqual(invoices.invoice_line_ids[0].product_id, self.product_a)

    def test_confirm_invoice_with_native_product_rule_and_unshared_product(self):
        """With native security rule, products with no access in both companies
        must prevent child invoice creation.
        """
        # ensure the catalog is shared even if product is in other company
        self.env.ref("product.product_comp_rule").write({"active": True})
        # Product is set to a specific company
        self.product_a.sudo().write({"company_id": self.company_a.id})
        # If product_multi_company is installed
        if "company_ids" in dir(self.product_a):
            self.product_a.sudo().write({"company_ids": [(6, 0, [self.company_a.id])]})
        with self.assertRaises(UserError):
            self._confirm_invoice_with_product()

    def test_purchase_attachement_out_invoice(self):
        # Sale Invoice PDF appears as attachment in the purchase invoice form.
        # From a Sale Invoice.
        self.invoice_company_a.action_post()
        invoice_company_b = self.account_move_obj.with_user(
            self.user_company_b.id
        ).search([("auto_invoice_id", "=", self.invoice_company_a.id)])
        invoice_b_pdf = self.env["ir.attachment"].search(
            [("res_model", "=", "account.move"), ("res_id", "=", invoice_company_b.id)]
        )
        self.assertEqual(len(invoice_b_pdf), 1)
        self.assertEqual(invoice_b_pdf.name, self.invoice_company_a.name + ".pdf")

    def test_purchase_attachement_in_invoice(self):
        # Sale Invoice PDF appears as attachment in the purchase invoice form.
        # From a Purchase Invoice.
        bill_company_a = Form(
            self.account_move_obj.with_company(self.company_a.id).with_context(
                default_move_type="in_invoice",
            )
        )
        bill_company_a.partner_id = self.partner_company_b
        bill_company_a.invoice_date = bill_company_a.date
        with bill_company_a.invoice_line_ids.new() as line_form:
            line_form.product_id = self.product_consultant_multi_company
            line_form.quantity = 1
            line_form.product_uom_id = self.env.ref("uom.product_uom_hour")
            line_form.price_unit = 450.0
        bill_company_a = bill_company_a.save()
        bill_company_a.action_post()

        invoice_company_b = self.account_move_obj.with_user(
            self.user_company_b.id
        ).search([("auto_invoice_id", "=", bill_company_a.id)])
        bill_a_pdf = self.env["ir.attachment"].search(
            [("res_model", "=", "account.move"), ("res_id", "=", bill_company_a.id)]
        )
        self.assertEqual(len(bill_a_pdf), 1)
        self.assertEqual(bill_a_pdf.name, invoice_company_b.name + ".pdf")
        invoice_company_b.button_cancel()
        invoice_company_b.button_draft()
        invoice_company_b.action_post()

    def test_shipping_partner_not_propagated(self):
        shipping_partner = self.env["res.partner"].create({"name": "Shipping Partner"})
        self.invoice_company_a.partner_shipping_id = shipping_partner
        bill = self._confirm_invoice_with_product()
        self.assertEqual(self.invoice_company_a.partner_shipping_id, shipping_partner)
        self.assertEqual(bill.partner_shipping_id, self.partner_company_a)

    def _confirm_invoice_with_product(self):
        # Confirm the invoice for company A
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        # Check destination invoice created in company B
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertEqual(len(invoices), 1)
        return invoices

    def test_invoice_full_refund(self):
        # Confirm the invoice for company A
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        # Open the account move reversal wizard
        # We use a form to pass the context properly to the depends_context
        # move_ids field
        context = {
            "active_model": "account.move",
            "active_ids": self.invoice_company_a.ids,
        }
        with Form(
            self.env["account.move.reversal"]
            .with_context(**context)
            .with_user(self.user_company_a.id)
        ) as wizard_form:
            wizard_form.reason = "Test refund"
        wizard = wizard_form.save()
        # Create the reversal move.
        wizard.modify_moves()
        refund = self.invoice_company_a.reversal_move_ids
        self.assertEqual(refund.move_type, "out_refund")
        self.assertEqual(refund.state, "posted")
        supplier_refund = self.account_move_obj.with_user(self.user_company_b).search(
            [("auto_invoice_id", "=", refund.id)]
        )
        self.assertEqual(len(supplier_refund), 1)
        self.assertEqual(supplier_refund.move_type, "in_refund")
        self.assertEqual(supplier_refund.amount_total, refund.amount_total)

    def test_confirm_invoice_intercompany_disabled(self):
        # ensure the catalog is shared
        self.env.ref("product.product_comp_rule").write({"active": False})
        # Disable the configuration in company A
        self.company_a.intercompany_invoicing = False
        # Confirm the invoice of company A
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        # Check that no destination invoice has been created in company B
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertFalse(invoices)

    def test_invoice_date(self):
        self.invoice_company_a.invoice_date = "2025-01-01"
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertEqual(invoices.invoice_date.strftime("%Y-%m-%d"), "2025-01-01")
        self.assertEqual(invoices.date.strftime("%Y-%m-%d"), "2025-01-01")

    def test_confirm_invoice_from_wizard(self):
        # ensure the catalog is shared
        self.env.ref("product.product_comp_rule").write({"active": False})
        # Make sure there are no taxes in target company for the used product
        self.product_a.with_user(
            self.user_company_b.id
        ).sudo().supplier_taxes_id = False
        # Confirm the invoice of company A
        wizard = (
            self.env["validate.account.move"]
            .with_context(
                active_model="account.move", active_ids=[self.invoice_company_a.id]
            )
            .create({})
        )
        wizard.with_user(self.user_company_a.id).validate_move()
        # Check destination invoice created in company B
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertTrue(invoices)

    def test_tax_exclude(self):
        """
        When the tax configuration is different between the two companies,
        the destination invoice must keep the same total as the origin invoice.
        Company A has tax excluded prices
        Company B has tax included prices
        """
        # ensure the catalog is shared
        self.env.ref("product.product_comp_rule").write({"active": False})
        # set the price_include_override to force the tax computation
        self.tax_company_a.price_include_override = "tax_excluded"
        self.tax_company_b.price_include_override = "tax_included"
        self.product_a.with_user(self.user_company_a).taxes_id = [
            Command.link(self.tax_company_a.id)
        ]
        self.product_a.with_user(self.user_company_b).supplier_taxes_id = [
            Command.link(self.tax_company_b.id)
        ]
        self.invoice_line_a.tax_ids = [Command.set(self.tax_company_a.ids)]
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertEqual(self.invoice_company_a.amount_untaxed, 450.0)
        self.assertEqual(self.invoice_company_a.amount_total, 495.0)
        self.assertEqual(invoices.amount_untaxed, 450.0)
        self.assertEqual(invoices.amount_total, 495.0)

    def test_tax_include(self):
        """
        When the tax configuration is different between the two companies,
        the destination invoice must keep the same total as the origin invoice.
        Company A has tax included prices
        Company B has tax excluded prices
        """
        # ensure the catalog is shared
        self.env.ref("product.product_comp_rule").write({"active": False})
        # set the price_include_override to force the tax computation
        self.tax_company_a.price_include_override = "tax_included"
        self.tax_company_b.price_include_override = "tax_excluded"
        self.product_a.with_user(self.user_company_a).taxes_id = [
            Command.link(self.tax_company_a.id)
        ]
        self.product_a.with_user(self.user_company_b).supplier_taxes_id = [
            Command.link(self.tax_company_b.id)
        ]
        self.invoice_line_a.tax_ids = [Command.set(self.tax_company_a.ids)]
        self.invoice_company_a.with_user(self.user_company_a.id).action_post()
        invoices = self.account_move_obj.with_user(self.user_company_b.id).search(
            [("auto_invoice_id", "=", self.invoice_company_a.id)]
        )
        self.assertEqual(self.invoice_company_a.amount_untaxed, 409.09)
        self.assertEqual(self.invoice_company_a.amount_total, 450.0)
        self.assertEqual(invoices.amount_untaxed, 409.09)
        self.assertEqual(invoices.amount_total, 450.0)
