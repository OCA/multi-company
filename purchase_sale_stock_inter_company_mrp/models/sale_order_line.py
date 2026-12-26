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

    def _get_intercompany_kit_qty_to_receive(self, sale_bom, purchase_bom, moves):
        done_moves = self.move_ids.filtered(
            lambda m: m.state == "done" and not m.scrapped
        )
        qty_delivered_by_bom_line = self._explode_intercompany_kit_qty(
            purchase_bom,
            (done_moves | moves)._get_intercompany_kit_qty_delivered(self, sale_bom),
        )
        purchase_moves = self.auto_purchase_line_id.sudo().move_ids
        qty_received_by_bom_line = (
            purchase_moves._get_intercompany_qty_received_by_bom_line()
        )
        return {
            bom_line: qty - qty_received_by_bom_line.get(bom_line, 0.0)
            for bom_line, qty in qty_delivered_by_bom_line.items()
        }
