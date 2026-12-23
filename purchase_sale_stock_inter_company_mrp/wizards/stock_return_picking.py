# Copyright 2026 Akretion (https://www.akretion.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from collections import defaultdict

from odoo import Command, models


class ReturnPickingLine(models.TransientModel):
    _inherit = "stock.return.picking.line"

    def _set_intercompany_return_qty(self, qty):
        for line in self:
            move = line.move_id
            returnable_qty = move.product_uom._compute_quantity(
                move.quantity, move.product_id.uom_id
            ) - sum(
                move.returned_move_ids.filtered(lambda m: m.state != "cancel").mapped(
                    "product_qty"
                )
            )
            line_qty = qty if line == self[-1] else min(qty, returnable_qty)
            line.quantity = line_qty
            qty -= line_qty


class ReturnPicking(models.TransientModel):
    _inherit = "stock.return.picking"

    def _create_intercompany_return_wizard(self, sale_return_picking):
        """Handle kits when returning an intercompany delivery picking (sale side).

        The base implementation matches the purchase return lines to the sale
        return lines by product, which is wrong for kits: the sale and
        purchase sides may have different BOMs and move structures (see
        ``StockPicking._set_intercompany_kit_quantities_done``).

        Recompute the returned kit quantity from the sale return moves, then
        explode it through the purchase BOM so that each purchase return line
        gets its own quantity.
        """
        receipt_moves = self.picking_id.intercompany_picking_id.sudo().move_ids
        if not self._is_intercompany_kit_return(sale_return_picking, receipt_moves):
            return super()._create_intercompany_return_wizard(sale_return_picking)
        return_qty = self._get_purchase_return_quantities(
            sale_return_picking, receipt_moves
        )
        purchase_return_wizard = self._new_intercompany_return_wizard()
        # Drop the return lines whose purchase line is not part of the sale
        # return.
        purchase_lines = sale_return_picking.move_ids.sale_line_id.auto_purchase_line_id
        exclude_moves = purchase_return_wizard.product_return_moves.filtered(
            lambda line: line.move_id.purchase_line_id not in purchase_lines
        )
        purchase_return_wizard.product_return_moves = [
            Command.unlink(prm.id) for prm in exclude_moves
        ]
        for (
            key,
            purchase_return_lines,
        ) in purchase_return_wizard.product_return_moves.grouped(
            lambda line: (line.move_id.purchase_line_id, line.move_id.bom_line_id)
        ).items():
            purchase_return_lines._set_intercompany_return_qty(return_qty[key])
        return purchase_return_wizard

    def _is_intercompany_kit_return(self, sale_return_picking, receipt_moves):
        purchase_lines = sale_return_picking.move_ids.sale_line_id.auto_purchase_line_id
        return bool(
            sale_return_picking.move_ids.bom_line_id
            or receipt_moves.filtered(
                lambda m: m.purchase_line_id in purchase_lines
            ).bom_line_id
        )

    def _get_purchase_return_quantities(self, sale_return_picking, receipt_moves):
        """Return the quantities to set on the purchase return lines.

        The quantities are keyed by ``(purchase line, BOM line)``, the BOM
        line being empty for the products received as such (kit product
        without purchase BOM, plain products of a mixed return), and
        expressed in the purchased product UoM. Keying by BOM line gives
        each component move the quantity of its own BOM line (important when
        the same product is used on several lines).
        """
        return_qty = defaultdict(float)
        no_bom_line = self.env["mrp.bom.line"]
        for sale_line, sale_return_moves in sale_return_picking.move_ids.grouped(
            "sale_line_id"
        ).items():
            if not sale_line:
                continue
            purchase_line = sale_line.auto_purchase_line_id
            receipt_line_moves = receipt_moves.filtered(
                lambda m, pl=purchase_line: m.purchase_line_id == pl
            )
            purchase_line_moves = purchase_line.sudo().move_ids
            product = sale_line.product_id
            sale_bom = sale_line.move_ids._get_intercompany_kit_bom(
                product, sale_line.company_id
            )
            purchase_bom = purchase_line_moves._get_intercompany_kit_bom(
                product, purchase_line_moves.company_id
            )
            if not sale_bom and not purchase_bom:
                # Plain product, not related to a kit: keep the returned
                # quantity as is.
                return_qty[(purchase_line, no_bom_line)] += sum(
                    sale_return_moves.mapped("product_qty")
                )
                continue
            (sale_return_moves | receipt_line_moves)._check_intercompany_kit_tracking()
            kit_qty_returned = sale_return_moves._get_intercompany_kit_qty_returned(
                sale_line, sale_bom
            )
            if not purchase_bom:
                return_qty[(purchase_line, no_bom_line)] += kit_qty_returned
                continue
            for bom_line, qty in purchase_bom._explode_intercompany_kit(
                product, kit_qty_returned
            ).items():
                return_qty[(purchase_line, bom_line)] += qty
        return return_qty
