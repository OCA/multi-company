# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _action_cancel(self):
        res = super()._action_cancel()
        self._cancel_intercompany_purchases()
        return res

    def _cancel_intercompany_purchases(self):
        """Cancel the inter-company purchases of the sales nothing was shipped on."""
        # sudo: the salesperson has no rights on purchases nor on the other company
        purchase_orders = (
            self.sudo()
            ._get_purchase_orders()
            .filtered(
                lambda purchase_order: purchase_order._is_intercompany_cancellable()
            )
        )
        purchase_orders.button_cancel()
