# Copyright 2026 360ERP (<https://www.360erp.com>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests import common, new_test_user


class TestResPartnerBankCompany(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_1 = cls.env.company
        cls.company_2 = cls.env["res.company"].create({"name": "Company 2"})
        cls.company_3 = cls.env["res.company"].create({"name": "Company 3"})
        cls.env.user.company_ids |= cls.company_2 | cls.company_3
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Shared partner",
                "company_ids": [Command.set((cls.company_1 | cls.company_2).ids)],
            }
        )
        cls.bank = (
            cls.env["res.partner.bank"]
            .with_company(cls.company_1)
            .create({"acc_number": "NL91ABNA0417164300", "partner_id": cls.partner.id})
        )

    def _create_bank(self, partner, acc_number):
        return self.env["res.partner.bank"].create(
            {"acc_number": acc_number, "partner_id": partner.id}
        )

    def test_company_id_partner_with_several_companies(self):
        """A bank account of a partner shared by several companies has no
        single company, whatever company it was created in."""
        self.assertFalse(self.bank.company_id)

    def test_company_id_partner_with_one_company(self):
        partner = self.env["res.partner"].create(
            {"name": "Partner 2", "company_ids": [Command.set(self.company_2.ids)]}
        )
        bank = self._create_bank(partner, "NL20INGB0001234567")
        self.assertEqual(bank.company_id, self.company_2)

    def test_company_id_partner_without_company(self):
        partner = self.env["res.partner"].create(
            {"name": "Partner 3", "company_ids": [Command.clear()]}
        )
        bank = self._create_bank(partner, "NL20INGB0001234568")
        self.assertFalse(bank.company_id)

    def test_company_id_follows_partner_companies(self):
        self.partner.company_ids = [Command.set(self.company_2.ids)]
        self.assertEqual(self.bank.company_id, self.company_2)
        self.partner.company_ids = [Command.link(self.company_3.id)]
        self.assertFalse(self.bank.company_id)
        self.partner.company_ids = [Command.clear()]
        self.assertFalse(self.bank.company_id)

    def test_company_id_stored(self):
        """The value is stored, so searching and grouping on it work."""
        self.env.flush_all()
        self.env.cr.execute(
            "SELECT company_id FROM res_partner_bank WHERE id = %s", (self.bank.id,)
        )
        self.assertIsNone(self.env.cr.fetchone()[0])
        self.partner.company_ids = [Command.set(self.company_2.ids)]
        self.env.flush_all()
        self.env.cr.execute(
            "SELECT company_id FROM res_partner_bank WHERE id = %s", (self.bank.id,)
        )
        self.assertEqual(self.env.cr.fetchone()[0], self.company_2.id)

    def test_visible_from_every_company_of_the_partner(self):
        user = new_test_user(
            self.env,
            login="bank_user_company_2",
            groups="base.group_partner_manager",
            company_id=self.company_2.id,
            company_ids=[Command.set(self.company_2.ids)],
        )
        Bank = self.env["res.partner.bank"].with_user(user)
        self.assertIn(self.bank, Bank.search([("partner_id", "=", self.partner.id)]))
        # The same account can't be added again: it is already there
        self.assertEqual(
            Bank.search([("sanitized_acc_number", "=", "NL91ABNA0417164300")]),
            self.bank,
        )

    def test_hidden_from_other_companies(self):
        user = new_test_user(
            self.env,
            login="bank_user_company_3",
            groups="base.group_partner_manager",
            company_id=self.company_3.id,
            company_ids=[Command.set(self.company_3.ids)],
        )
        Bank = self.env["res.partner.bank"].with_user(user)
        self.assertNotIn(self.bank, Bank.search([]))
