# Copyright 2013-Today Odoo SA
# Copyright 2016-2019 Chafique DELLI @ Akretion
# Copyright 2018-2019 Tecnativa - Carlos Dauden
# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def _prepare_sale_order_data(
        self, name, partner, dest_company, direct_delivery_address
    ):
        # Add additional fields when the purchase_stock module is installed.
        new_order = super()._prepare_sale_order_data(
            name, partner, dest_company, direct_delivery_address
        )
        delivery_address = (
            direct_delivery_address
            or self.picking_type_id.warehouse_id.partner_id
            or False
        )
        if delivery_address:
            new_order.update({"partner_shipping_id": delivery_address.id})
        potential_warehouse = self.env["stock.warehouse"].search(
            [
                ("partner_id", "=", self.partner_id.id),
                ("company_id", "=", dest_company.id),
            ],
            limit=1,
        )
        warehouse = (
            potential_warehouse
            or dest_company.warehouse_id.company_id == dest_company
            and dest_company.warehouse_id
            or False
        )
        if warehouse:
            new_order.update({"warehouse_id": warehouse.id})
        return new_order

    def _inter_company_create_sale_order(self, dest_company):
        res = super()._inter_company_create_sale_order(dest_company)
        # Invalidate the computed field to force its recomputation.
        # When `stock_picking_batch` is installed,
        # the picking state is used in many places, so it is computed and cached.
        # At this point, however, it is not recomputed automatically.
        # Since the sale order is created after the picking,
        # these fields are not updated automatically.
        # We therefore trigger a manual recomputation to ensure consistency.
        self.invalidate_recordset(["intercompany_sale_order_id"])
        self.picking_ids._compute_state()
        return res

    def _is_intercompany_cancellable(self):
        """Tell whether this purchase follows the cancellation of all its sales."""
        self.ensure_one()
        return (
            self.company_id.cancel_intercompany_purchase
            and self.state not in ("cancel", "done")
            and self.intercompany_sale_order_id
            and all(order.state == "cancel" for order in self._get_sale_orders())
            and not self._is_intercompany_shipped()
        )

    def _is_intercompany_shipped(self):
        """Tell whether the selling company delivered or this company received."""
        self.ensure_one()
        delivery_moves = self.intercompany_sale_order_id.order_line.move_ids.filtered(
            lambda move: move.picking_code == "outgoing"
        )
        moves = delivery_moves | self.order_line.move_ids
        return "done" in moves.mapped("state")
