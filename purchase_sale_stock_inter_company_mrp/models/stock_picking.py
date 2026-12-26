# Copyright 2024 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _set_intercompany_kit_quantities_done(self, purchase, purchase_picking):
        """Define the kit quantities received on the reception picking.

        Kits are handled here because the sale and purchase sides may have
        different move structures, depending on where the phantom BOM is
        defined:

        * 'purchase-kit':
            - BOM on the PO side, the purchase picking receives components
              (N moves);
            - no BOM on the SO side, the sale picking delivers the kit
              product (1 move);
        * 'sale-kit':
            - no BOM on the PO side, the purchase side receives the kit
              product (1 move);
            - BOM on the SO side, the sale side delivers components
              (N moves);
        * 'sale-purchase-kit':
            - BOM on both sides (possibly different);
            - both pickings hold component moves.

        In every case the number of kits received equals the number of kits
        delivered (the same goods are sold and purchased); only the BOM and
        UoM used to decompose them may differ.
        """
        kit_moves = super()._set_intercompany_kit_quantities_done(
            purchase, purchase_picking
        )
        is_return = self._is_intercompany_return_reception()
        for sale_line, sale_moves in self.move_ids.grouped("sale_line_id").items():
            purchase_moves = self._get_intercompany_purchase_pending_moves(
                sale_line, purchase_picking
            )
            if not purchase_moves and not is_return:
                continue
            sale_bom, purchase_bom = sale_line._get_intercompany_kit_boms()
            if not sale_bom and not purchase_bom:
                continue
            (sale_moves | purchase_moves)._check_intercompany_kit_tracking()
            qty_to_receive_by_bom_line = sale_line._get_intercompany_kit_qty_to_receive(
                sale_bom, purchase_bom, self.env["stock.move"]
            )
            sign = -1 if is_return else 1
            for bom_line, moves in purchase_moves.grouped("bom_line_id").items():
                moves._set_intercompany_qty_done(
                    sign * qty_to_receive_by_bom_line[bom_line]
                )
            kit_moves |= sale_moves
        return kit_moves
