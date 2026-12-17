# © 2023 David BEAL @ Akretion
# Copyright (C) 2026 - Today: GRAP (http://www.grap.coop)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo_test_helper import FakeModelLoader

from odoo.tests import common


class Test(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.partner_view = cls.env.ref("base.view_partner_form")

        # Load a test model using odoo_test_helper
        cls.loader = FakeModelLoader(cls.env, cls.__module__)
        cls.loader.backup_registry()
        from .fake_models import ResPartner

        cls.loader.update_registry((ResPartner,))

    @classmethod
    def tearDownClass(cls):
        cls.loader.restore_registry()
        return super().tearDownClass()

    def test_class_company_with_group(self):
        self.env.user.groups_id += self.env.ref("base.group_multi_company")
        fields_info = self.env["res.partner"].fields_get()
        self.assertIn(
            "building", fields_info["phone"].get("company_dependent_css_class", "")
        )
        self.assertNotIn(
            "building", fields_info["name"].get("company_dependent_css_class", "")
        )

    def test_class_company_without_group(self):
        fields_info = self.env["res.partner"].fields_get()
        self.assertNotIn(
            "building", fields_info["phone"].get("company_dependent_css_class", "")
        )
        self.assertNotIn(
            "building", fields_info["name"].get("company_dependent_css_class", "")
        )
