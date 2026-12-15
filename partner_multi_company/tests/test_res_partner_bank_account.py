# Copyright 2026 360ERP (<https://www.360erp.com>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest import SkipTest

from odoo import Command
from odoo.modules.registry import Registry
from odoo.tests import Form, get_db_name, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestResPartnerBankAccount(AccountTestInvoicingCommon):
    """Bank accounts of a partner shared by several companies must be usable
    in payments and vendor bills of every one of those companies, not only in
    the company where they were created."""

    @classmethod
    def setUpClass(cls):
        # partner_multi_company does not depend on account
        if "account.payment" not in Registry(get_db_name()):
            raise SkipTest("account is not installed")
        super().setUpClass()
        cls.company_1 = cls.company_data["company"]
        cls.company_data_2 = cls.setup_other_company(name="Company 2")
        cls.company_2 = cls.company_data_2["company"]
        cls.env.user.company_ids |= cls.company_1 | cls.company_2
        cls.shared_partner = cls.env["res.partner"].create(
            {
                "name": "Shared vendor",
                "company_ids": [Command.set((cls.company_1 | cls.company_2).ids)],
            }
        )
        # Created while working in the first company
        cls.shared_bank = (
            cls.env["res.partner.bank"]
            .with_company(cls.company_1)
            .create(
                {
                    "acc_number": "NL91ABNA0417164300",
                    "partner_id": cls.shared_partner.id,
                    "allow_out_payment": True,
                }
            )
        )
        cls.single_partner = cls.env["res.partner"].create(
            {
                "name": "Vendor of company 1",
                "company_ids": [Command.set(cls.company_1.ids)],
            }
        )
        cls.single_bank = cls.env["res.partner.bank"].create(
            {
                "acc_number": "NL20INGB0001234567",
                "partner_id": cls.single_partner.id,
                "allow_out_payment": True,
            }
        )

    def _vendor_payment(self, partner, company_data):
        return (
            self.env["account.payment"]
            .with_company(company_data["company"])
            .create(
                {
                    "payment_type": "outbound",
                    "partner_type": "supplier",
                    "partner_id": partner.id,
                    "amount": 100.0,
                    "journal_id": company_data["default_journal_bank"].id,
                }
            )
        )

    def test_vendor_payment_in_second_company(self):
        payment = self._vendor_payment(self.shared_partner, self.company_data_2)
        self.assertIn(self.shared_bank, payment.available_partner_bank_ids)
        self.assertEqual(payment.partner_bank_id, self.shared_bank)
        # _check_company on partner_bank_id accepts it
        payment.action_post()
        self.assertEqual(payment.state, "in_process")

    def test_vendor_payment_form_in_second_company(self):
        with Form(
            self.env["account.payment"].with_company(self.company_2),
            view="account.view_account_payment_form",
        ) as payment_form:
            payment_form.payment_type = "outbound"
            payment_form.partner_id = self.shared_partner
        self.assertEqual(payment_form.record.partner_bank_id, self.shared_bank)

    def test_vendor_payment_in_first_company(self):
        payment = self._vendor_payment(self.shared_partner, self.company_data)
        self.assertEqual(payment.partner_bank_id, self.shared_bank)

    def test_vendor_bill_and_register_payment_in_second_company(self):
        bill = self.init_invoice(
            "in_invoice",
            partner=self.shared_partner,
            amounts=[100.0],
            company=self.company_2,
            post=True,
        )
        self.assertEqual(bill.partner_bank_id, self.shared_bank)
        wizard = (
            self.env["account.payment.register"]
            .with_company(self.company_2)
            .with_context(active_model="account.move", active_ids=bill.ids)
            .create({})
        )
        self.assertIn(self.shared_bank, wizard.available_partner_bank_ids)
        self.assertEqual(wizard.partner_bank_id, self.shared_bank)
        payment = wizard._create_payments()
        self.assertEqual(payment.partner_bank_id, self.shared_bank)
        self.assertEqual(payment.company_id, self.company_2)

    def test_single_company_partner_keeps_restriction(self):
        """A partner of one company keeps its bank account in that company."""
        self.assertEqual(self.single_bank.company_id, self.company_1)
        # Not saved and as superuser: the partner itself can't be used or even
        # read in the second company
        payment = (
            self.env["account.payment"]
            .sudo()
            .with_company(self.company_2)
            .new(
                {
                    "payment_type": "outbound",
                    "partner_type": "supplier",
                    "partner_id": self.single_partner.id,
                    "journal_id": self.company_data_2["default_journal_bank"].id,
                }
            )
        )
        self.assertNotIn(self.single_bank, payment.available_partner_bank_ids)
        payment = self._vendor_payment(self.single_partner, self.company_data)
        self.assertEqual(payment.partner_bank_id, self.single_bank)

    def test_company_bank_journal(self):
        """Bank accounts of the companies themselves keep working on journals."""
        journal = self.company_data_2["default_journal_bank"]
        company_bank = self.env["res.partner.bank"].create(
            {
                "acc_number": "NL02RABO0123456789",
                "partner_id": self.company_2.partner_id.id,
            }
        )
        journal.bank_account_id = company_bank
        self.assertEqual(journal.bank_account_id, company_bank)
