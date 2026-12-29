# Copyright 2026 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import models


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    def _prepare_new_lot_vals(self):
        vals = super()._prepare_new_lot_vals()
        companies = self.product_id.sudo().company_ids
        companies = companies | companies.all_child_ids
        if "company_id" not in vals and self.company_id in companies:
            vals["company_id"] = self.company_id.id
        return vals
