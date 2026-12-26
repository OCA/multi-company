# Copyright 2021 Camptocamp
# Copyright 2022 Akretion (Florian Mounier <florian.mounier@akretion.com>)
# Copyright 2023 Cetmix OÜ
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare


class StockPicking(models.Model):
    _inherit = "stock.picking"

    intercompany_parent_id = fields.Many2one(
        comodel_name="stock.picking",
        string="Intercompany Origin Picking",
        check_company=False,
        copy=False,
        help="Picking in another company that triggered the creation of this "
        "counterpart picking.",
    )
    intercompany_child_ids = fields.One2many(
        comodel_name="stock.picking",
        inverse_name="intercompany_parent_id",
        string="Intercompany Counterpart Pickings",
        help="Counterpart pickings created in other companies from this picking.",
    )
    has_counterpart = fields.Boolean(
        compute="_compute_has_counterpart",
        store=True,
        compute_sudo=True,
        index=True,
        help="True if this picking has at least one intercompany counterpart "
        "(parent or child).",
    )
    can_create_out_counterpart = fields.Boolean(
        compute="_compute_can_create_out_counterpart",
        help="Technical field: True when a delivery counterpart can be created "
        "from this reception (used to show the action button).",
    )

    @api.depends("intercompany_parent_id", "intercompany_child_ids")
    def _compute_has_counterpart(self):
        for picking in self:
            picking.has_counterpart = bool(
                picking.intercompany_parent_id or picking.intercompany_child_ids
            )

    @api.depends(
        "state",
        "company_id",
        "partner_id",
        "location_id",
        "location_dest_id",
        "intercompany_parent_id",
        "intercompany_child_ids",
    )
    def _compute_can_create_out_counterpart(self):
        for picking in self:
            picking.can_create_out_counterpart = bool(
                picking._get_counterpart_company("out")
            )

    # -------------------------------------------------------------------------
    # Counterpart creation logic
    # -------------------------------------------------------------------------

    def _get_counterpart_company(self, mode):
        """Return the company that should receive the counterpart picking for
        *self* in the given *mode* ('in' or 'out'), False otherwise.

        Mode 'in'  — triggered by a delivery (→ customer): create a reception.
        Mode 'out' — triggered by a reception (← supplier): create a delivery.
        """
        self.ensure_one()
        if mode not in ("in", "out"):
            raise ValueError(f"Invalid mode: {mode}")
        if not self._is_counterpart_source(mode):
            return False

        company = (
            self.env["res.company"]
            .sudo()
            .search(
                [("partner_id", "=", self.partner_id.commercial_partner_id.id)], limit=1
            )
        )
        # Only create a counterpart toward a *different* company.
        if not company or company == self.company_id:
            return False

        # Respect the creation mode configured on the target company.
        if company.intercompany_picking_creation_mode not in (mode, "both"):
            return False

        if not self._check_intercompany_company(company, mode):
            return False

        return company

    def _is_counterpart_source(self, mode):
        if self.state == "cancel" or (mode == "out" and self.state == "done"):
            return False
        # Skip if already linked to avoid loops and duplicates.
        if self.has_counterpart:
            return False
        # Check that the source location matches the expected usage for this mode.
        # Mode 'in': the picking goes *to* a customer location.
        # Mode 'out': the picking comes *from* a supplier location.
        if mode == "in":
            return (
                self.location_dest_id.usage == "customer"
                and self.location_id.usage != "supplier"
            )
        return self.location_id.usage == "supplier"

    def _check_intercompany_company(self, company, mode):
        """Hook allowing submodules to veto counterpart creation.

        Return False to prevent the counterpart from being created for *company*
        in the given *mode*.  Overriding this method should also update the
        domain returned by :meth:`_remaining_out_counterpart_picking_domain`
        accordingly so that the scheduled action stays consistent.
        """
        return True

    def _create_counterpart_picking(self, mode):
        """Create and confirm a counterpart picking for *self* in *mode*.

        Returns the newly created picking, or an empty recordset if no
        counterpart should be created.
        """
        self.ensure_one()

        company = self._get_counterpart_company(mode)
        if not company:
            return self.env["stock.picking"]

        intercompany_type = getattr(company, f"intercompany_{mode}_type_id")
        warehouse = intercompany_type.warehouse_id or (
            self.env["stock.warehouse"]
            .sudo()
            .search([("company_id", "=", company.id)], limit=1)
        )
        intercompany_type = intercompany_type or getattr(warehouse, f"{mode}_type_id")
        if not intercompany_type:
            raise UserError(
                _(
                    "No intercompany %(mode)s operation type is configured "
                    "for %(company)s.",
                    mode=mode,
                    company=company.display_name,
                )
            )

        vals = self._prepare_counterpart_picking_vals(
            company, intercompany_type, warehouse, mode
        )
        picking = self.env["stock.picking"].sudo().create(vals)
        # Lock the origin picking to prevent modifications after counterpart creation.
        self.is_locked = True
        picking.action_confirm()
        return picking

    def _prepare_counterpart_picking_vals(
        self, company, intercompany_type, warehouse, mode
    ):
        """Return the values dict used to create the counterpart picking.

        Mode 'in'  (delivery → reception):
            source location : Suppliers (virtual, shared)
            dest   location : company stock
        Mode 'out' (reception → delivery):
            source location : company stock
            dest   location : Customers (virtual, shared)
        """
        supplier_location = self.env.ref("stock.stock_location_suppliers")
        customer_location = self.env.ref("stock.stock_location_customers")

        if mode == "in":
            location_src = supplier_location
            location_dest = (
                intercompany_type.default_location_dest_id or warehouse.lot_stock_id
            )
        else:
            location_src = (
                intercompany_type.default_location_src_id or warehouse.lot_stock_id
            )
            location_dest = customer_location

        move_ids, move_line_ids = self._prepare_counterpart_move_vals(
            company, intercompany_type, location_src, location_dest
        )

        vals = {
            "partner_id": self.company_id.partner_id.id,
            "company_id": company.id,
            "origin": self.name,
            "picking_type_id": intercompany_type.id,
            "state": "draft",
            "location_id": location_src.id,
            "location_dest_id": location_dest.id,
            "intercompany_parent_id": self.id,
            "move_ids": move_ids,
            "move_line_ids": move_line_ids,
            "scheduled_date": self.scheduled_date,
            "priority": self.priority,
        }
        return vals

    def _prepare_counterpart_move_vals(
        self, company, intercompany_type, location_src, location_dest
    ):
        """Build the Command lists for moves and move lines of the counterpart."""
        common_move_vals = {
            "company_id": company.id,
            "location_id": location_src.id,
            "location_dest_id": location_dest.id,
            "location_final_id": False,
            "picking_type_id": intercompany_type.id,
            "warehouse_id": False,
            "route_ids": [Command.clear()],
            "rule_id": False,
            "group_id": False,
            "scrap_id": False,
            "restrict_partner_id": False,
            "orderpoint_id": False,
        }
        move_fields = self.env["stock.move"]._fields
        common_move_vals.update(
            {
                field_name: False
                for field_name in (
                    "sale_line_id",
                    "purchase_line_id",
                    "created_production_id",
                    "production_id",
                    "raw_material_production_id",
                    "unbuild_id",
                    "consume_unbuild_id",
                    "operation_id",
                    "bom_line_id",
                    "byproduct_id",
                )
                if field_name in move_fields
            }
        )
        common_line_vals = {
            "company_id": company.id,
            "location_id": location_src.id,
            "location_dest_id": location_dest.id,
            "picking_type_id": intercompany_type.id,
            "package_id": False,
            "result_package_id": False,
            "package_level_id": False,
            "owner_id": False,
            "consume_line_ids": [Command.clear()],
            "produce_line_ids": [Command.clear()],
        }
        line_fields = self.env["stock.move.line"]._fields
        common_line_vals.update(
            {
                field_name: False
                for field_name in ("workorder_id", "production_id")
                if field_name in line_fields
            }
        )

        move_ids = []
        for sm in self.move_ids.sudo():
            move_vals = sm.with_company(company).copy_data(
                dict(
                    common_move_vals,
                    intercompany_origin_move_id=sm.id,
                )
            )[0]
            move_ids.append(Command.create(move_vals))

        move_line_ids = []
        for ln in self.move_line_ids.sudo():
            line_vals = ln.with_company(company).copy_data(
                dict(
                    common_line_vals,
                    intercompany_origin_line_id=ln.id,
                    lot_id=False,
                    lot_name=False,
                    move_id=False,
                )
            )[0]
            move_line_ids.append(Command.create(line_vals))

        return move_ids, move_line_ids

    def _create_counterpart_pickings(self, mode):
        """Create counterpart pickings for all pickings in *self* for *mode*.

        Returns a list of (origin_picking, counterpart_picking) tuples for
        pickings where a counterpart was actually created.
        """
        counterparts = []
        for picking in self:
            counterpart = picking._create_counterpart_picking(mode)
            if counterpart:
                picking._finalize_counterpart_picking(counterpart)
                counterparts.append((picking, counterpart))
        return counterparts

    def _finalize_counterpart_picking(self, counterpart_picking):
        """Apply optional post-creation synchronisations to the counterpart.

        Submodules can extend this hook.  This base implementation handles:

        - **Sync Done Quantities** (``intercompany_sync_qty_done``): copy the
          ``quantity`` (done) from each origin move line to the corresponding
          counterpart move line, matched via ``intercompany_origin_line_id``.
        - **Share Lots / Serial Numbers** (``intercompany_share_lot``): remove
          ``company_id`` from lots used on the origin picking so they become
          visible in all companies, then assign them to the matching counterpart
          move lines.
        """
        if not counterpart_picking or self.state != "done":
            return
        dest_company = counterpart_picking.sudo().company_id
        sync_qty = dest_company.intercompany_sync_qty_done
        share_lot = dest_company.intercompany_share_lot
        if not sync_qty and not share_lot:
            return

        for cp_line in counterpart_picking.sudo().move_line_ids.filtered(
            "intercompany_origin_line_id"
        ):
            origin_line = cp_line.intercompany_origin_line_id
            vals = {}
            if sync_qty:
                vals["quantity"] = origin_line.quantity
            if share_lot and origin_line.lot_id:
                vals["lot_id"] = self._share_lot(origin_line.lot_id, dest_company).id
            if vals:
                cp_line.write(vals)

    def _split_for_counterpart_backorder(self, counterpart_picking):
        if not counterpart_picking.company_id.intercompany_sync_qty_done:
            return
        counterpart_backorders = counterpart_picking.backorder_ids.filtered(
            lambda backorder: not backorder.intercompany_parent_id
            and backorder.state not in ("done", "cancel")
        )
        cp_moves_by_origin = {
            origin_move: cp_moves
            for origin_move, cp_moves in counterpart_backorders.move_ids.grouped(
                "intercompany_origin_move_id"
            ).items()
            if origin_move.picking_id == self
            and origin_move.state not in ("draft", "done", "cancel")
        }
        if not cp_moves_by_origin:
            return
        backorder_move_by_origin = {}
        split_origin_moves = self.env["stock.move"]
        split_vals = []
        for origin_move, cp_moves in cp_moves_by_origin.items():
            qty = sum(cp_moves.mapped("product_qty"))
            if (
                float_compare(
                    qty,
                    origin_move.product_qty,
                    precision_rounding=origin_move.product_id.uom_id.rounding,
                )
                >= 0
            ):
                backorder_move_by_origin[origin_move] = origin_move
                continue
            split_vals += origin_move._split(qty)
            split_origin_moves |= origin_move
        split_moves = self.env["stock.move"].create(split_vals)
        backorder_move_by_origin.update(
            zip(split_origin_moves, split_moves, strict=False)
        )
        split_moves.with_context(
            bypass_entire_pack=True, bypass_procurement_creation=True
        )._action_confirm(merge=False)
        split_origin_moves._reserve_demand_only()
        backorder = self._create_backorder(
            backorder_moves=self.env["stock.move"].concat(
                *backorder_move_by_origin.values()
            )
        )
        for origin_move, cp_moves in cp_moves_by_origin.items():
            cp_moves.intercompany_origin_move_id = backorder_move_by_origin[origin_move]
        counterpart_backorders.intercompany_parent_id = backorder

    def _link_counterparts_to_backorders(self):
        cp_moves = self.env["stock.move"].search(
            [
                ("intercompany_origin_move_id", "in", self.backorder_ids.move_ids.ids),
                ("state", "not in", ("done", "cancel")),
            ]
        )
        for (cp_picking, backorder), moves in cp_moves.grouped(
            lambda move: (move.picking_id, move.intercompany_origin_move_id.picking_id)
        ).items():
            if moves != cp_picking._get_moves_to_backorder():
                cp_picking = cp_picking._create_backorder(backorder_moves=moves)
            cp_picking.intercompany_parent_id = backorder

    def _sync_from_done_counterpart_picking(self, counterpart_picking):
        dest_company = counterpart_picking.sudo().company_id
        sync_qty = dest_company.intercompany_sync_qty_done
        share_lot = dest_company.intercompany_share_lot
        if not sync_qty and not share_lot:
            return

        for cp_move in counterpart_picking.sudo().move_ids:
            origin_move = cp_move.intercompany_origin_move_id
            if not origin_move or origin_move.state in ("done", "cancel"):
                continue
            if not sync_qty and not cp_move.move_line_ids.lot_id:
                continue
            line_vals = [
                Command.create(
                    self._prepare_origin_line_vals(
                        cp_line, origin_move, sync_qty, share_lot
                    )
                )
                for cp_line in cp_move.move_line_ids
            ]
            origin_move.move_line_ids.unlink()
            origin_move.move_line_ids = line_vals

    def _prepare_origin_line_vals(self, cp_line, origin_move, sync_qty, share_lot):
        vals = {
            "product_id": cp_line.product_id.id,
            "product_uom_id": cp_line.product_uom_id.id,
            "location_id": origin_move.location_id.id,
            "location_dest_id": origin_move.location_dest_id.id,
            "picking_id": origin_move.picking_id.id,
            "quantity": cp_line.quantity if sync_qty else 0.0,
        }
        if share_lot and cp_line.lot_id:
            vals["lot_id"] = self._share_lot(cp_line.lot_id, origin_move.company_id).id
        return vals

    def _share_lot(self, lot, company):
        """Return the lot to use in *company* for *lot*.

        *lot* is made company-independent (``company_id`` emptied), so that it
        is visible in every company. A lot without company cannot have the name
        and product of another lot (``stock.lot._check_unique_lot``): when such
        a lot exists, the lot of *company* with that name is used, created if
        needed.
        """
        lot = lot.sudo()
        if not lot.company_id:
            return lot
        homonyms = lot.search(
            [
                ("product_id", "=", lot.product_id.id),
                ("name", "=", lot.name),
                ("id", "!=", lot.id),
            ]
        )
        if not homonyms:
            lot.company_id = False
            return lot
        return homonyms.filtered(lambda homonym: homonym.company_id == company)[
            :1
        ] or lot.create(
            {
                "name": lot.name,
                "product_id": lot.product_id.id,
                "company_id": company.id,
            }
        )

    # -------------------------------------------------------------------------
    # Overrides of standard stock actions
    # -------------------------------------------------------------------------

    def _action_done(self):
        """Create 'in' counterpart pickings once the delivery is done."""
        res = super()._action_done()
        self._create_counterpart_pickings("in")
        self.sudo()._link_counterparts_to_backorders()
        for picking in self.sudo().filtered("intercompany_parent_id"):
            origin = picking.intercompany_parent_id
            if origin.state not in ("done", "cancel"):
                origin._split_for_counterpart_backorder(picking)
                origin._sync_from_done_counterpart_picking(picking)
        return res

    def action_split_transfer(self):
        res = super().action_split_transfer()
        self.sudo()._link_counterparts_to_backorders()
        return res

    def action_create_counterpart(self):
        """Manually create 'out' counterpart pickings from reception pickings.

        This action is triggered by the 'Create Counterpart' button shown on
        reception pickings whose partner is an inter-company partner configured
        with 'Delivery Only' or 'Create Both' mode.
        """
        if not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError(
                _("Only inventory administrators can create counterpart pickings.")
            )
        self._create_counterpart_pickings("out")
        return True

    def action_cancel(self):
        """Also cancel intercompany child pickings when cancelling a picking."""
        self.invalidate_recordset()
        for picking in self.sudo():
            done_children = picking.intercompany_child_ids.filtered(
                lambda child: child.state == "done"
            )
            if done_children:
                raise UserError(
                    _(
                        "You cannot cancel %(picking)s because its intercompany "
                        "counterpart %(counterparts)s is already done.",
                        picking=picking.name,
                        counterparts=", ".join(done_children.mapped("name")),
                    )
                )
        res = super().action_cancel()
        for picking in self.sudo():
            picking.intercompany_child_ids.filtered(
                lambda child: child.state != "cancel"
            ).action_cancel()
        return res

    def action_toggle_is_locked(self):
        """Prevent unlocking a picking that has intercompany counterparts."""
        self.invalidate_recordset()
        if self.is_locked and self.has_counterpart:
            raise UserError(
                _("You cannot unlock a picking that has an intercompany counterpart.")
            )
        return super().action_toggle_is_locked()

    # -------------------------------------------------------------------------
    # Scheduled action / remaining counterparts
    # -------------------------------------------------------------------------

    def _remaining_out_counterpart_picking_domain(self, companies):
        """Return the domain of reception pickings that still need a delivery
        counterpart to be created (used by the scheduled action).

        *companies* is the recordset of companies that have 'out' or 'both'
        creation mode configured.
        """
        return [
            ("state", "not in", ("cancel", "done")),
            (
                "partner_id.commercial_partner_id",
                "in",
                companies.mapped("partner_id").ids,
            ),
            ("has_counterpart", "=", False),
            ("location_id.usage", "=", "supplier"),
        ]

    def _remaining_out_counterpart_picking(self):
        """Return reception pickings that still need a delivery counterpart."""
        companies = (
            self.env["res.company"]
            .sudo()
            .search(
                [
                    (
                        "intercompany_picking_creation_mode",
                        "in",
                        ("out", "both"),
                    )
                ]
            )
        )
        return (
            self.env["stock.picking"]
            .sudo()
            .search(self._remaining_out_counterpart_picking_domain(companies))
        )

    def _create_remaining_out_counterpart(self):
        """Scheduled action: create delivery counterparts for all eligible
        reception pickings that do not yet have one."""
        self._remaining_out_counterpart_picking()._create_counterpart_pickings("out")
