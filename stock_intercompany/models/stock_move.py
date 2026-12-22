# Copyright 2021 Camptocamp
# Copyright 2022 Akretion (Florian Mounier <florian.mounier@akretion.com>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import fields, models
from odoo.tools import float_compare


class StockMove(models.Model):
    _inherit = "stock.move"

    intercompany_origin_move_id = fields.Many2one(
        "stock.move",
        check_company=False,
        copy=False,
        help="Move in another company that originated this counterpart move.",
    )

    def _prepare_merge_moves_distinct_fields(self):
        return super()._prepare_merge_moves_distinct_fields() + [
            "intercompany_origin_move_id"
        ]

    def _prepare_move_split_vals(self, qty):
        vals = super()._prepare_move_split_vals(qty)
        origin_picking = self.picking_id.sudo().intercompany_parent_id
        if origin_picking and origin_picking.state not in ("done", "cancel"):
            vals["intercompany_origin_move_id"] = self.intercompany_origin_move_id.id
        return vals

    def _reserve_demand_only(self):
        over_reserved = self.filtered(
            lambda move: float_compare(
                move.quantity,
                move.product_uom_qty,
                precision_rounding=move.product_uom.rounding,
            )
            > 0
        )
        over_reserved._do_unreserve()
        over_reserved._action_assign()

    def _search_picking_for_assignation_domain(self):
        """Exclude pickings that already have an intercompany counterpart
        so that new moves are not accidentally merged into a locked picking."""
        domain = super()._search_picking_for_assignation_domain()
        domain += [("has_counterpart", "=", False)]
        return domain
