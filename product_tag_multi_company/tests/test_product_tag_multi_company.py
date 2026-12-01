# Copyright 2026 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestProductTagMultiCompany(BaseCommon):
    _test_user_groups = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a = cls.env["res.company"].create({"name": "Company A"})
        cls.company_b = cls.env["res.company"].create({"name": "Company B"})
        Tag = cls.env["product.tag"]
        cls.tag_shared = Tag.create({"name": "Shared Tag"})
        cls.tag_a = Tag.create({"name": "Tag A", "company_id": cls.company_a.id})
        cls.tag_b = Tag.create({"name": "Tag B", "company_id": cls.company_b.id})
        Template = cls.env["product.template"]
        cls.product_shared = Template.create({"name": "Shared Product"})
        cls.product_a = Template.create(
            {"name": "Product A", "company_id": cls.company_a.id}
        )
        cls.user_b = new_test_user(
            cls.env,
            login="user_b",
            groups="base.group_user",
            company_id=cls.company_b.id,
            company_ids=[Command.set(cls.company_b.ids)],
        )

    def test_tag_no_default_company(self):
        self.assertFalse(self.env["product.tag"].create({"name": "New"}).company_id)

    def test_tag_company_consistency(self):
        self.product_shared.product_tag_ids = self.tag_shared
        self.product_a.product_tag_ids = self.tag_shared | self.tag_a
        self.assertEqual(self.product_a.product_tag_ids, self.tag_shared | self.tag_a)
        for product, tag in (
            (self.product_shared, self.tag_a),
            (self.product_a, self.tag_b),
        ):
            with (
                self.subTest(product=product.name, tag=tag.name),
                self.assertRaises(UserError),
            ):
                product.product_tag_ids = tag

    def test_variant_additional_tag_company_consistency(self):
        variant = self.product_a.product_variant_id
        variant.additional_product_tag_ids = self.tag_a
        self.assertEqual(variant.additional_product_tag_ids, self.tag_a)
        with self.assertRaises(UserError):
            variant.additional_product_tag_ids = self.tag_b

    def test_tag_side_company_consistency(self):
        self.tag_shared.product_template_ids = [Command.link(self.product_a.id)]
        self.assertIn(self.tag_shared, self.product_a.product_tag_ids)
        variant_a = self.product_a.product_variant_id
        variant_shared = self.product_shared.product_variant_id
        for tag, vals in (
            (self.tag_b, {"product_template_ids": [Command.link(self.product_a.id)]}),
            (self.tag_a, {"product_product_ids": [Command.link(variant_shared.id)]}),
            (self.tag_shared, {"company_id": self.company_b.id}),
        ):
            with self.subTest(tag=tag.name, vals=vals), self.assertRaises(UserError):
                tag.write(vals)
        self.tag_a.product_product_ids = [Command.link(variant_a.id)]
        with self.assertRaises(UserError):
            self.tag_a.company_id = self.company_b

    def test_tag_record_rule(self):
        tags = (
            self.env["product.tag"]
            .with_user(self.user_b)
            .search([("id", "in", (self.tag_shared | self.tag_a | self.tag_b).ids)])
        )
        self.assertEqual(tags, self.tag_shared | self.tag_b)
