# Copyright 2022 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.fields import Domain


class ProductCategory(models.Model):
    _inherit = "product.category"
    _check_company_auto = True

    company_id = fields.Many2one(
        comodel_name="res.company",
        index=True,
    )
    parent_id = fields.Many2one(check_company=True)
    child_id = fields.One2many(check_company=True)

    @api.model
    def _search(self, domain, *args, **kwargs):
        domain = Domain(domain)
        if not any(
            cond.field_expr == "company_id" for cond in domain.iter_conditions()
        ):
            domain &= Domain(
                "company_id", "in", [False] + self.env.user.company_ids.ids
            )
        return super()._search(domain, *args, **kwargs)
