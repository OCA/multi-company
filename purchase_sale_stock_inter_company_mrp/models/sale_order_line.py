# Copyright 2026 Akretion (https://www.akretion.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _get_intercompany_kit_boms(self):
        purchase_line = self.auto_purchase_line_id.sudo()
        sale_bom = self.move_ids._get_intercompany_kit_bom(
            self.product_id, self.company_id
        )
        purchase_bom = purchase_line.move_ids._get_intercompany_kit_bom(
            self.product_id, purchase_line.company_id
        )
        return sale_bom, purchase_bom

    def _explode_intercompany_kit_qty(self, purchase_bom, kit_qty):
        if not purchase_bom:
            return {self.env["mrp.bom.line"]: kit_qty}
        return purchase_bom._explode_intercompany_kit(self.product_id, kit_qty)
