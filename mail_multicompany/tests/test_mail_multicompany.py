# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import Command
from odoo.tests.common import TransactionCase


class TestMailMultiCompany(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_demo = cls.env["res.users"].create(
            {"name": "Demo", "login": "demo", "email": "demo@demo.com"}
        )
        cls.user_demo.partner_id.company_id = False
        company_obj = cls.env["res.company"]
        server_obj = cls.env["ir.mail_server"]
        cls.company1 = company_obj.create({"name": "Company 1"})
        cls.company2 = company_obj.create({"name": "Company 2"})
        cls.user_demo.write(
            {
                "company_id": cls.company1.id,
                "company_ids": [
                    Command.link(cls.company1.id),
                    Command.link(cls.company2.id),
                ],
            }
        )
        cls.server1 = server_obj.create({"name": "server 1", "smtp_host": "teset.smtp"})
        cls.server2 = server_obj.create({"name": "server 1", "smtp_host": "test.smtp"})

    def _create_message(self, records=None):
        vals_list = [
            {
                "reply_to": "test.reply@example.com",
                "email_from": "test.from@example.com",
                "author_id": self.user_demo.partner_id.id,
            }
        ]
        if records:
            vals_list = [
                dict(vals_list[0], model=record._name, res_id=record.id)
                for record in records
            ]
        return self.env["mail.message"].with_user(self.user_demo).create(vals_list)

    def test_01_mail_message_shared_server_fallback(self):
        # no company server: a server without company matching the from is used
        self.server1.from_filter = "other.example.org"
        self.server2.from_filter = "example.com"
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id, self.server2)

        # only servers of another company: none is set on message
        (self.server1 | self.server2).company_id = self.company2
        msg = self._create_message()
        self.assertFalse(msg.mail_server_id)

    def test_02_mail_message_company_restriction(self):
        # set company 1 on server 1
        # server on message should be server 1
        self.server1.write({"company_id": self.company1.id})
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id.id, self.server1.id)

        # Set company 2 on server 1
        # Server on message should be the shared server 2 as the company on
        # user is still Company 1
        self.server1.write({"company_id": self.company2.id})
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id.id, self.server2.id)

        # Set company 2 on user
        # Server on message should be server 1
        self.user_demo.write({"company_id": self.company2.id})
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id.id, self.server1.id)

        # Set Company 1 on server 1
        # Set Company 2 on server 2
        # Server on message should be server 2
        self.server1.write({"company_id": self.company1.id})
        self.server2.write({"company_id": self.company2.id})
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id.id, self.server2.id)

        # Set Company 1 on user
        # Server on message should be server 1
        self.user_demo.write({"company_id": self.company1.id})
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id.id, self.server1.id)

    def test_03_mail_message_record_company(self):
        # the record company wins over the user company, per message
        self.server1.company_id = self.company1
        self.server2.company_id = self.company2
        partners = self.env["res.partner"].create(
            [
                {"name": "Partner 1", "company_id": self.company1.id},
                {"name": "Partner 2", "company_id": self.company2.id},
                {"name": "Partner 3", "company_id": self.company2.id},
            ]
        )
        msgs = self._create_message(partners)
        self.assertEqual(
            [msg.record_company_id for msg in msgs],
            [self.company1, self.company2, self.company2],
        )
        self.assertEqual(
            [msg.mail_server_id for msg in msgs],
            [self.server1, self.server2, self.server2],
        )

    def test_04_mail_message_skip_personal_server(self):
        # a personal (user-owned) server is never picked for the company
        self.server1.write(
            {
                "company_id": self.company1.id,
                "owner_user_id": self.env.user.id,
                "from_filter": self.env.user.email,
                "sequence": 1,
            }
        )
        self.server2.write({"company_id": self.company1.id, "sequence": 2})
        msg = self._create_message()
        self.assertEqual(msg.mail_server_id, self.server2)
