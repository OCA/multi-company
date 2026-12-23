# Copyright 2021 Camptocamp
# Copyright 2022 Akretion (Florian Mounier <florian.mounier@akretion.com>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import fields, models
from odoo.tools import float_compare, float_is_zero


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

    def _create_backorder(self):
        split_moves = self.filtered(lambda move: move._is_split_by_backorder())
        backorder_moves = super()._create_backorder()
        split_moves.sudo()._split_counterpart_moves(backorder_moves)
        return backorder_moves

    def _is_split_by_backorder(self):
        precision = self.env["decimal.precision"].precision_get(
            "Product Unit of Measure"
        )
        if (
            float_compare(
                self.quantity, self.product_uom_qty, precision_digits=precision
            )
            >= 0
        ):
            return False
        qty_split = self.product_uom._compute_quantity(
            self.product_uom_qty - self.quantity,
            self.product_id.uom_id,
            rounding_method="HALF-UP",
        )
        return not float_is_zero(
            qty_split, precision_rounding=self.product_id.uom_id.rounding
        )

    def _split_counterpart_moves(self, backorder_moves):
        counterpart_moves = self.search(
            [
                ("intercompany_origin_move_id", "in", self.ids),
                ("state", "not in", ("draft", "done", "cancel")),
            ]
        )
        if not counterpart_moves:
            return
        backorder_move_by_origin = dict(zip(self, backorder_moves, strict=True))
        split_vals = []
        for origin_move, cp_moves in counterpart_moves.grouped(
            "intercompany_origin_move_id"
        ).items():
            backorder_move = backorder_move_by_origin[origin_move]
            parented_moves = cp_moves.filtered(
                lambda cp_move, origin_move=origin_move: (
                    cp_move.picking_id.intercompany_parent_id == origin_move.picking_id
                )
            )
            (cp_moves - parented_moves).intercompany_origin_move_id = backorder_move
            split_vals += parented_moves._split_keeping_qty(
                origin_move.product_qty, backorder_move
            )
        split_moves = self.create(split_vals)
        split_moves.with_context(
            bypass_entire_pack=True, bypass_procurement_creation=True
        )._action_confirm(merge=False)
        counterpart_moves._reserve_demand_only()

    def _split_keeping_qty(self, qty, backorder_move):
        split_vals = []
        for move in self:
            rounding = move.product_id.uom_id.rounding
            if float_compare(qty, 0.0, precision_rounding=rounding) > 0:
                split_vals += move._split(max(move.product_qty - qty, 0.0))
                qty -= move.product_qty
            else:
                move.intercompany_origin_move_id = backorder_move
        for vals in split_vals:
            vals["intercompany_origin_move_id"] = backorder_move.id
        return split_vals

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
