# Copyright 2024 ForgeFlow S.L.
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, new_test_user


class TestMassMailingMultiCompany(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_model = cls.env["res.company"]
        cls.mailing_model = cls.env["mailing.mailing"]
        cls.mailing_list_model = cls.env["mailing.list"]
        cls.mailing_contact_model = cls.env["mailing.contact"]
        cls.mailing_subscription_model = cls.env["mailing.subscription"]
        cls.mailing_contact_model.search([]).unlink()

        cls.company_1 = cls.company_model.create({"name": "Company 1"})
        cls.company_2 = cls.company_model.create({"name": "Company 2"})

        cls.mailing_list = cls.mailing_list_model.create(
            {
                "name": "Test Mailing List",
                "company_id": cls.company_1.id,
            }
        )

        cls.mailing_contact_1 = cls.mailing_contact_model.create(
            {
                "name": "Test Contact 1",
                "email": "contact1@example.com",
                "company_id": cls.company_1.id,
            }
        )
        cls.mailing_contact_2 = cls.mailing_contact_model.create(
            {
                "name": "Test Contact 2",
                "email": "contact2@example.com",
                "company_id": cls.company_1.id,
            }
        )
        cls.mailing_contact_3 = cls.mailing_contact_model.create(
            {
                "name": "Test Contact 3",
                "email": "contact3@example.com",
                "company_id": cls.company_2.id,
            }
        )
        cls.mailing_contact_4 = cls.mailing_contact_model.create(
            {
                "name": "Test Contact 4",
                "email": "contact4@example.com",
            }
        )

        cls.mailing = cls.mailing_model.create(
            {
                "subject": "Test",
                "mailing_domain": [("is_blacklisted", "=", False)],
                "company_id": cls.company_1.id,
                "mailing_model_id": cls.env.ref(
                    "mass_mailing.model_mailing_contact"
                ).id,
            }
        )

    def test_recipients_filtered_by_company(self):
        contacts = (
            self.mailing_contact_1
            | self.mailing_contact_2
            | self.mailing_contact_3
            | self.mailing_contact_4
        )
        for company, expected in (
            (self.company_1, contacts - self.mailing_contact_3),
            (self.company_2, self.mailing_contact_3 | self.mailing_contact_4),
            (self.company_model, contacts),
        ):
            with self.subTest(company=company.name):
                self.mailing.company_id = company
                self.mailing.invalidate_recordset(["total"])
                self.assertEqual(
                    sorted(self.mailing._get_recipients()), sorted(expected.ids)
                )
                self.assertEqual(self.mailing.total, len(expected))
                self.assertEqual(self.mailing.recipients_count, len(expected))

    def test_total_multi_mailing(self):
        mailing_2 = self.mailing.copy({"company_id": self.company_2.id})
        mailings = self.mailing | mailing_2
        mailings.invalidate_recordset(["total"])
        self.assertEqual(mailings.mapped("total"), [3, 2])

    def test_ab_testing_sample_within_company(self):
        self.mailing.write({"ab_testing_enabled": True, "ab_testing_pc": 50})
        company_contacts = (
            self.mailing_contact_1 | self.mailing_contact_2 | self.mailing_contact_4
        )
        self.assertEqual(self.mailing.total, 1)
        recipients = self.mailing._get_recipients()
        self.assertEqual(len(recipients), 1)
        self.assertIn(recipients[0], company_contacts.ids)

    def test_mailing_list_recipients(self):
        self.mailing_list.contact_ids = [
            Command.link(self.mailing_contact_1.id),
            Command.link(self.mailing_contact_3.id),
        ]
        self.mailing.write(
            {
                "mailing_model_id": self.env.ref("mass_mailing.model_mailing_list").id,
                "contact_list_ids": [Command.set(self.mailing_list.ids)],
            }
        )
        self.assertEqual(self.mailing._get_recipients(), self.mailing_contact_1.ids)
        self.assertEqual(self.mailing.total, 1)

    def test_recipient_model_without_company(self):
        self.mailing.write(
            {
                "mailing_model_id": self.env.ref("base.model_res_country").id,
                "mailing_domain": [("code", "in", ["BE", "FR"])],
            }
        )
        self.assertEqual(len(self.mailing._get_recipients()), 2)
        self.assertEqual(self.mailing.total, 2)

    def test_subscription_company(self):
        subscription = self.mailing_subscription_model.create(
            {
                "contact_id": self.mailing_contact_3.id,
                "list_id": self.mailing_list.id,
            }
        )
        self.assertEqual(subscription.company_id, self.company_2)

    def test_record_rules(self):
        user = new_test_user(
            self.env,
            login="mailing_user_company_2",
            groups="mass_mailing.group_mass_mailing_user",
            company_id=self.company_2.id,
            company_ids=[Command.set(self.company_2.ids)],
        )
        for record in (self.mailing, self.mailing_list, self.mailing_contact_1):
            with self.subTest(model=record._name):
                record_2 = record.copy({"company_id": False})
                visible = record.with_user(user).search(
                    [("id", "in", (record | record_2).ids)]
                )
                self.assertEqual(visible, record_2)
                with self.assertRaises(AccessError):
                    record.with_user(user).read(["company_id"])
