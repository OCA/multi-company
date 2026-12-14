# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def button_cancel(self):
        # Odoo refuses to cancel the locked sale order of the other company
        self.sudo().intercompany_sale_order_id.filtered("locked").action_unlock()
        return super().button_cancel()

    def _is_auto_cancellable(self):
        if not super()._is_auto_cancellable():
            return False
        # The selling company may have delivered before this one received
        delivery_moves = self.intercompany_sale_order_id.order_line.move_ids.filtered(
            lambda move: move.picking_code == "outgoing"
        )
        return "done" not in delivery_moves.mapped("state")
