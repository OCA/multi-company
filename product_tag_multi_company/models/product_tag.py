# Copyright 2024 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ProductTag(models.Model):
    _inherit = "product.tag"
    _check_company_auto = True

    company_id = fields.Many2one(comodel_name="res.company")

    @api.constrains("company_id", "product_template_ids", "product_product_ids")
    def _check_product_company(self):
        tags = self.sudo()
        tags.product_template_ids._check_company(["product_tag_ids"])
        tags.product_product_ids._check_company(["additional_product_tag_ids"])
