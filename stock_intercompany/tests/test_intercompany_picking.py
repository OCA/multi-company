# Copyright 2021 Camptocamp
# Copyright 2022 Akretion (Florian Mounier <florian.mounier@akretion.com>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from unittest import mock

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import RecordCapturer

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestIntercompanyCommon(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company_obj = cls.env["res.company"]
        cls.company1 = company_obj.create({"name": "Company A"})
        cls.company2 = company_obj.create({"name": "Company B"})
        cls.user_demo = cls.env["res.users"].create(
            {
                "login": "firstnametest",
                "name": "User Demo",
                "email": "firstnametest@example.org",
                "company_id": cls.company1.id,
                "company_ids": [
                    Command.link(cls.company1.id),
                    Command.link(cls.company2.id),
                ],
                "groups_id": [
                    Command.link(cls.env.ref("base.group_user").id),
                    Command.link(cls.env.ref("stock.group_stock_user").id),
                    Command.link(cls.env.ref("stock.group_stock_manager").id),
                ],
            }
        )
        cls.picking_type_out_company1 = (
            cls.env["stock.picking.type"]
            .sudo()
            .search(
                [
                    ("company_id", "=", cls.company1.id),
                    ("name", "=", "Delivery Orders"),
                ],
                limit=1,
            )
        )
        cls.picking_type_out_company2 = (
            cls.env["stock.picking.type"]
            .sudo()
            .search(
                [
                    ("company_id", "=", cls.company2.id),
                    ("name", "=", "Delivery Orders"),
                ],
                limit=1,
            )
        )
        cls.picking_type_in_company1 = (
            cls.env["stock.picking.type"]
            .sudo()
            .search(
                [("company_id", "=", cls.company1.id), ("name", "=", "Receipts")],
                limit=1,
            )
        )
        cls.picking_type_in_company2 = (
            cls.env["stock.picking.type"]
            .sudo()
            .search(
                [("company_id", "=", cls.company2.id), ("name", "=", "Receipts")],
                limit=1,
            )
        )
        cls.company1.intercompany_in_type_id = cls.picking_type_in_company1
        cls.company2.intercompany_in_type_id = cls.picking_type_in_company2
        cls.company1.intercompany_out_type_id = cls.picking_type_out_company1
        cls.company2.intercompany_out_type_id = cls.picking_type_out_company2

        cls.product1 = cls.env["product.product"].create(
            {
                "name": "Product A",
                "type": "consu",
                "is_storable": True,
                "categ_id": cls.env.ref("product.product_category_all").id,
                "qty_available": 100,
            }
        )
        cls.product2 = cls.env["product.product"].create(
            {
                "name": "Product B",
                "type": "consu",
                "is_storable": True,
                "categ_id": cls.env.ref("product.product_category_all").id,
                "qty_available": 50,
            }
        )
        cls.product3 = cls.env["product.product"].create(
            {
                "name": "Product C",
                "type": "consu",
                "is_storable": True,
                "categ_id": cls.env.ref("product.product_category_all").id,
                "qty_available": 5,
            }
        )
        cls.stock_location = (
            cls.env["stock.location"]
            .sudo()
            .search(
                [("name", "=", "Stock"), ("company_id", "=", cls.company1.id)],
                limit=1,
            )
        )
        cls.stock_location2 = (
            cls.env["stock.location"]
            .sudo()
            .search(
                [("name", "=", "Stock"), ("company_id", "=", cls.company2.id)],
                limit=1,
            )
        )
        cls.uom_unit = cls.env.ref("uom.product_uom_unit")

    def _make_picking(
        self,
        company,
        partner,
        picking_type,
        location,
        location_dest,
        product=None,
        qty=1.0,
    ):
        """Helper: create, add a move line and confirm a picking."""
        product = product or self.product1
        picking = (
            self.env["stock.picking"]
            .with_context(default_company_id=company.id)
            .with_user(self.user_demo)
            .create(
                {
                    "partner_id": partner.id,
                    "picking_type_id": picking_type.id,
                    "location_id": location.id,
                    "location_dest_id": location_dest.id,
                }
            )
        )
        self.env["stock.move.line"].create(
            {
                "location_id": location.id,
                "location_dest_id": location_dest.id,
                "product_id": product.id,
                "product_uom_id": self.uom_unit.id,
                "quantity": qty,
                "picking_id": picking.id,
            }
        )
        return picking

    def _get_counterpart(self, picking):
        counterpart = (
            self.env["stock.picking"]
            .sudo()
            .search([("intercompany_parent_id", "=", picking.id)])
        )
        self.assertEqual(len(counterpart), 1)
        return counterpart


class TestIntercompanyDelivery(TestIntercompanyCommon):
    def _assert_counterpart_locations(self, counterpart):
        """The counterpart moves and move lines must use the counterpart
        picking locations, not the origin ones."""
        for move in counterpart.move_ids:
            self.assertEqual(move.location_id, counterpart.location_id)
            self.assertEqual(move.location_dest_id, counterpart.location_dest_id)
        for line in counterpart.move_line_ids:
            self.assertEqual(line.location_id, counterpart.location_id)
            self.assertEqual(line.location_dest_id, counterpart.location_dest_id)

    def _assert_procurement_values_reset(self, picking, counterpart):
        """The counterpart moves must not inherit the procurement values of
        the origin company."""
        self.assertTrue(picking.move_ids.location_final_id)
        self.assertTrue(picking.move_ids.warehouse_id)
        self.assertTrue(picking.move_ids.route_ids)
        self.assertTrue(picking.move_ids.group_id)
        self.assertTrue(picking.move_ids.restrict_partner_id)
        self.assertTrue(picking.move_ids.orderpoint_id)
        self.assertTrue(picking.move_line_ids.owner_id)
        self.assertTrue(picking.move_line_ids.result_package_id)
        self.assertTrue(counterpart.move_ids)
        for move in counterpart.move_ids:
            self.assertFalse(move.location_final_id)
            self.assertFalse(move.warehouse_id)
            self.assertFalse(move.route_ids)
            self.assertFalse(move.rule_id)
            self.assertNotEqual(move.group_id, picking.move_ids.group_id)
            self.assertFalse(move.restrict_partner_id)
            self.assertFalse(move.orderpoint_id)
        for line in counterpart.move_line_ids:
            self.assertFalse(line.owner_id)
            self.assertFalse(line.result_package_id)

    def _set_procurement_values(self, picking):
        warehouse = self.picking_type_out_company1.warehouse_id
        group = self.env["procurement.group"].create({"name": picking.name})
        owner = self.env["res.partner"].create({"name": "Owner"})
        orderpoint = self.env["stock.warehouse.orderpoint"].create(
            {
                "product_id": self.product1.id,
                "location_id": self.stock_location.id,
                "warehouse_id": warehouse.id,
                "company_id": self.company1.id,
            }
        )
        picking.move_ids.write(
            {
                "warehouse_id": warehouse.id,
                "route_ids": [Command.set(warehouse.route_ids.ids)],
                "location_final_id": picking.location_dest_id.id,
                "group_id": group.id,
                "restrict_partner_id": owner.id,
                "orderpoint_id": orderpoint.id,
            }
        )
        package = self.env["stock.quant.package"].create(
            {"company_id": self.company1.id}
        )
        picking.move_line_ids.write(
            {"owner_id": owner.id, "result_package_id": package.id}
        )

    def test_counterpart_in_resets_procurement_values(self):
        self.company2.intercompany_picking_creation_mode = "in"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        self._set_procurement_values(picking)
        picking.button_validate()
        self._assert_procurement_values_reset(picking, picking.intercompany_child_ids)

    def test_counterpart_out_resets_procurement_values(self):
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        self._set_procurement_values(picking)
        picking.action_create_counterpart()
        self._assert_procurement_values_reset(picking, picking.intercompany_child_ids)

    def test_picking_creation(self):
        self.company2.intercompany_picking_creation_mode = "in"
        warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", self.company1.id)], limit=1
        )
        stock_location = warehouse.lot_stock_id
        custs_location = self.env.ref("stock.stock_location_customers")
        custs_location.company_id = False
        self.product1.company_id = False
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            stock_location,
            custs_location,
        )
        with RecordCapturer(self.env["stock.picking"], []) as rc:
            picking.action_confirm()
            picking.button_validate()

        counterpart = rc.records
        self.assertEqual(len(counterpart), 1)
        self.assertEqual(counterpart.intercompany_parent_id, picking)
        self.assertEqual(picking.intercompany_child_ids, counterpart)
        self.assertTrue(picking.has_counterpart)
        self.assertTrue(counterpart.has_counterpart)
        self.assertEqual(len(counterpart.move_ids), len(picking.move_ids))
        for cp_move, move in zip(counterpart.move_ids, picking.move_ids, strict=False):
            self.assertEqual(cp_move.intercompany_origin_move_id, move)
        self.assertEqual(len(counterpart.move_line_ids), len(picking.move_line_ids))
        for cp_line, line in zip(
            counterpart.move_line_ids, picking.move_line_ids, strict=False
        ):
            self.assertEqual(cp_line.intercompany_origin_line_id, line)

    def test_picking_creation_same_company(self):
        """A delivery to a partner that is not an intercompany partner
        must not trigger any counterpart creation."""
        regular_partner = self.env["res.partner"].create({"name": "External Partner"})
        picking = self._make_picking(
            self.company1,
            regular_partner,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()

        self.assertFalse(picking.has_counterpart)

    def test_picking_creation_own_company_partner(self):
        self.company1.intercompany_picking_creation_mode = "both"
        picking = self._make_picking(
            self.company1,
            self.company1.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()
        self.assertFalse(picking.intercompany_child_ids)

    def test_create_counterpart_picking_without_company(self):
        picking = self._make_picking(
            self.company1,
            self.env["res.partner"].create({"name": "External Partner"}),
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        self.assertEqual(
            picking._create_counterpart_picking("in"), self.env["stock.picking"]
        )

    def test_create_counterpart_pickings_returns_pairs(self):
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        pairs = picking._create_counterpart_pickings("out")
        self.assertTrue(picking.intercompany_child_ids)
        self.assertEqual(pairs, [(picking, picking.intercompany_child_ids)])

    def test_picking_creation_in(self):
        """Validating a delivery toward company2 must create one receipt
        in company2 (mode 'in')."""
        self.company2.intercompany_picking_creation_mode = "in"
        self.assertEqual(
            self.env["stock.picking"]
            .with_context(default_company_id=self.company2.id)
            .with_user(self.user_demo)
            .sudo()
            .search_count([("picking_type_id", "=", self.picking_type_in_company2.id)]),
            0,
        )
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()

        self.assertTrue(picking.is_locked)
        self.assertTrue(picking.has_counterpart)

        counterpart = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company2.id)
            .with_user(self.user_demo)
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_in_company2.id)])
        )
        self.assertEqual(len(counterpart), 1)
        self.assertNotEqual(counterpart, picking)
        self.assertEqual(counterpart.intercompany_parent_id, picking)
        self.assertEqual(picking.intercompany_child_ids[0], counterpart)
        self.assertEqual(
            counterpart.location_id, self.env.ref("stock.stock_location_suppliers")
        )
        self.assertEqual(counterpart.location_dest_id, self.stock_location2)
        self._assert_counterpart_locations(counterpart)

    def test_picking_creation_in_with_backorder(self):
        """A partial delivery creates a counterpart for the done quantity
        only, the backorder gets its own counterpart once done."""
        self.company2.intercompany_picking_creation_mode = "in"
        picking = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .with_user(self.user_demo)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "picking_type_id": self.picking_type_out_company1.id,
                    "location_id": self.stock_location.id,
                    "location_dest_id": self.env.ref(
                        "stock.stock_location_customers"
                    ).id,
                    "move_ids": [
                        Command.create(
                            {
                                "name": self.product1.name,
                                "product_id": self.product1.id,
                                "product_uom_qty": 5.0,
                                "product_uom": self.uom_unit.id,
                                "location_id": self.stock_location.id,
                                "location_dest_id": self.env.ref(
                                    "stock.stock_location_customers"
                                ).id,
                            }
                        )
                    ],
                }
            )
        )
        picking.action_confirm()
        picking.move_ids.quantity = 2.0
        Form.from_action(self.env, picking.button_validate()).save().process()
        backorder = picking.backorder_ids
        self.assertEqual(backorder.move_ids.product_uom_qty, 3.0)
        self.assertEqual(picking.intercompany_child_ids.move_ids.product_uom_qty, 2.0)
        self.assertFalse(backorder.intercompany_child_ids)

        backorder.move_ids.quantity = 3.0
        backorder.button_validate()
        self.assertEqual(backorder.intercompany_child_ids.move_ids.product_uom_qty, 3.0)

    def test_picking_creation_out(self):
        """In mode 'out', confirming a reception from company2 and clicking
        'Create Counterpart' must create one delivery in company2."""
        self.company2.intercompany_picking_creation_mode = "out"
        self.assertEqual(
            self.env["stock.picking"]
            .with_context(default_company_id=self.company2.id)
            .with_user(self.user_demo)
            .sudo()
            .search_count(
                [("picking_type_id", "=", self.picking_type_out_company2.id)]
            ),
            0,
        )
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        self.assertTrue(picking.can_create_out_counterpart)
        self.assertTrue(picking.action_create_counterpart())
        self.assertFalse(picking.can_create_out_counterpart)

        self.assertTrue(picking.is_locked)
        self.assertTrue(picking.has_counterpart)

        counterpart = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company2.id)
            .with_user(self.user_demo)
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_out_company2.id)])
        )
        self.assertEqual(len(counterpart), 1)
        self.assertNotEqual(counterpart, picking)
        self.assertEqual(counterpart.intercompany_parent_id, picking)
        self.assertEqual(picking.intercompany_child_ids[0], counterpart)
        self.assertEqual(counterpart.location_id, self.stock_location2)
        self.assertEqual(
            counterpart.location_dest_id,
            self.env.ref("stock.stock_location_customers"),
        )
        self._assert_counterpart_locations(counterpart)

    def test_picking_creation_out_done_reception(self):
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        self.assertTrue(picking.can_create_out_counterpart)
        picking.button_validate()
        self.assertEqual(picking.state, "done")

        self.assertFalse(picking.can_create_out_counterpart)
        picking.action_create_counterpart()
        self.assertFalse(picking.intercompany_child_ids)

    def test_picking_creation_out_refused_to_stock_user(self):
        self.company2.intercompany_picking_creation_mode = "out"
        stock_user = new_test_user(
            self.env,
            login="stock_user",
            groups="stock.group_stock_user",
            company_id=self.company1.id,
            company_ids=[Command.set((self.company1 | self.company2).ids)],
        )
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        with self.assertRaises(AccessError):
            picking.with_user(stock_user).action_create_counterpart()
        self.assertFalse(picking.intercompany_child_ids)

    def test_picking_creation_in_wrong_mode(self):
        """In mode 'out', a delivery must not trigger a receipt counterpart."""
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()
        picking.action_create_counterpart()

        counterpart = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company2.id)
            .with_user(self.user_demo)
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_in_company2.id)])
        )
        self.assertEqual(len(counterpart), 0)

    def test_picking_creation_out_wrong_mode(self):
        """In mode 'in', a reception must not auto-trigger a delivery
        counterpart (it requires a manual action or scheduled action)."""
        self.company2.intercompany_picking_creation_mode = "in"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        # No call to action_create_counterpart — must stay silent.

        counterpart = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company2.id)
            .with_user(self.user_demo)
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_out_company2.id)])
        )
        self.assertEqual(len(counterpart), 0)

    def test_dropship_no_in_counterpart(self):
        """A dropship from company2 must not create a receipt in company2."""
        self.company2.intercompany_picking_creation_mode = "both"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        self.assertTrue(picking.can_create_out_counterpart)
        picking.button_validate()
        self.assertFalse(picking.intercompany_child_ids)

    def test_picking_creation_mode_both(self):
        """In mode 'both', a delivery triggers a receipt AND a reception triggers
        a delivery (via manual action)."""
        self.company2.intercompany_picking_creation_mode = "both"

        picking_out = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking_in = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking_out.action_confirm()
        picking_out.button_validate()
        picking_in.action_confirm()
        picking_in.action_create_counterpart()

        counterpart_in = (
            self.env["stock.picking"]
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_in_company2.id)])
        )
        counterpart_out = (
            self.env["stock.picking"]
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_out_company2.id)])
        )
        self.assertEqual(len(counterpart_in), 1)
        self.assertEqual(len(counterpart_out), 1)
        self.assertEqual(counterpart_in.intercompany_parent_id, picking_out)
        self.assertEqual(counterpart_out.intercompany_parent_id, picking_in)
        self.assertEqual(picking_out.intercompany_child_ids[0], counterpart_in)
        self.assertEqual(picking_in.intercompany_child_ids[0], counterpart_out)

    def test_picking_creation_mode_none(self):
        """With no mode set, no counterpart is created in either direction."""
        self.company2.intercompany_picking_creation_mode = False

        picking_out = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking_in = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking_out.action_confirm()
        picking_out.button_validate()
        picking_in.action_confirm()
        picking_in.action_create_counterpart()

        self.assertEqual(
            self.env["stock.picking"]
            .sudo()
            .search_count(
                [
                    (
                        "picking_type_id",
                        "in",
                        [
                            self.picking_type_in_company2.id,
                            self.picking_type_out_company2.id,
                        ],
                    )
                ]
            ),
            0,
        )

    def test_picking_creation_with_contact_partner(self):
        """A counterpart is created when the transfer partner is a contact of
        the inter-company company partner."""
        self.company2.intercompany_picking_creation_mode = "in"
        contact = self.env["res.partner"].create(
            {
                "name": "Company B contact",
                "parent_id": self.company2.partner_id.id,
            }
        )
        picking = self._make_picking(
            self.company1,
            contact,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()

        self._get_counterpart(picking)

    def test_cancel_propagates_to_child(self):
        """Cancelling a picking with an intercompany child must also cancel
        the child."""
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        picking.action_create_counterpart()

        counterpart = (
            self.env["stock.picking"]
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_out_company2.id)])
        )
        picking.action_cancel()
        self.assertEqual(picking.state, "cancel")
        self.assertEqual(counterpart.state, "cancel")

    def test_cancel_refused_when_counterpart_done(self):
        """Cancelling a picking whose intercompany counterpart is already done
        must be refused with an explicit error."""
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        picking.action_create_counterpart()

        counterpart = (
            self.env["stock.picking"]
            .sudo()
            .search([("picking_type_id", "=", self.picking_type_out_company2.id)])
        )
        self.assertEqual(len(counterpart), 1)
        for line in counterpart.move_line_ids:
            line.quantity = line.intercompany_origin_line_id.quantity
        counterpart.button_validate()
        self.assertEqual(counterpart.state, "done")

        with self.assertRaisesRegex(UserError, "intercompany counterpart"):
            picking.action_cancel()
        self.assertNotEqual(picking.state, "cancel")

    def test_no_unlock_after_counterpart_creation(self):
        """A locked picking with a counterpart cannot be unlocked."""
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        self.assertTrue(picking.is_locked)
        picking.action_toggle_is_locked()
        self.assertFalse(picking.is_locked)

        picking.action_create_counterpart()
        self.assertTrue(picking.is_locked)
        self.assertTrue(picking.has_counterpart)
        with self.assertRaises(UserError):
            picking.action_toggle_is_locked()

    def test_no_move_grouping_after_counterpart_creation(self):
        """New moves must not be grouped into a picking that already has
        an intercompany counterpart."""
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        self.assertEqual(len(picking.move_ids), 1)

        # Add a second move — before counterpart creation it groups into picking.
        ml2 = self.env["stock.move.line"].create(
            {
                "company_id": picking.company_id.id,
                "location_id": self.env.ref("stock.stock_location_suppliers").id,
                "location_dest_id": self.stock_location.id,
                "product_id": self.product2.id,
                "product_uom_id": self.uom_unit.id,
                "quantity": 2.0,
            }
        )
        move2 = self.env["stock.move"].create(
            {
                "name": "Move:" + ml2.product_id.display_name,
                "product_id": ml2.product_id.id,
                "product_uom_qty": ml2.quantity,
                "product_uom": ml2.product_uom_id.id,
                "location_id": ml2.location_id.id,
                "location_dest_id": ml2.location_dest_id.id,
                "picking_type_id": picking.picking_type_id.id,
                "company_id": picking.company_id.id,
                "partner_id": picking.partner_id.id,
                "move_line_ids": [(4, ml2.id)],
            }
        )
        move2._action_confirm()
        self.assertEqual(move2.picking_id, picking)
        self.assertEqual(len(picking.move_ids), 2)

        picking.action_create_counterpart()
        self.assertTrue(picking.has_counterpart)

        # After counterpart creation, a new move must NOT be merged into picking.
        ml3 = self.env["stock.move.line"].create(
            {
                "company_id": picking.company_id.id,
                "location_id": self.env.ref("stock.stock_location_suppliers").id,
                "location_dest_id": self.stock_location.id,
                "product_id": self.product3.id,
                "product_uom_id": self.uom_unit.id,
                "quantity": 3.0,
            }
        )
        move3 = self.env["stock.move"].create(
            {
                "name": "Move:" + ml3.product_id.display_name,
                "product_id": ml3.product_id.id,
                "product_uom_qty": ml3.quantity,
                "product_uom": ml3.product_uom_id.id,
                "location_id": ml3.location_id.id,
                "location_dest_id": ml3.location_dest_id.id,
                "picking_type_id": picking.picking_type_id.id,
                "company_id": picking.company_id.id,
                "partner_id": picking.partner_id.id,
                "move_line_ids": [(4, ml3.id)],
            }
        )
        move3._action_confirm()
        self.assertNotEqual(move3.picking_id, picking)
        self.assertEqual(len(picking.move_ids), 2)

    def test_remaining_out_counterpart_filter(self):
        """The scheduled-action domain must return only eligible reception
        pickings and exclude already-counterparted ones."""
        self.company2.intercompany_picking_creation_mode = "out"
        self.assertEqual(
            len(self.env["stock.picking"]._remaining_out_counterpart_picking()), 0
        )

        eligible = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        eligible.action_confirm()

        # A delivery (wrong direction) must not appear.
        wrong_way = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        wrong_way.action_confirm()

        # A second eligible picking without a move line yet.
        simple_eligible = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .with_user(self.user_demo)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "location_id": self.env.ref("stock.stock_location_suppliers").id,
                    "location_dest_id": self.stock_location.id,
                    "picking_type_id": self.picking_type_in_company1.id,
                }
            )
        )

        # A picking that already has a counterpart must be excluded.
        already_done = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        already_done.action_confirm()
        already_done.action_create_counterpart()

        remaining = self.env["stock.picking"]._remaining_out_counterpart_picking()
        self.assertEqual(remaining, eligible | simple_eligible)

        self.env["stock.picking"]._create_remaining_out_counterpart()
        self.assertTrue(eligible.has_counterpart)
        self.assertTrue(simple_eligible.has_counterpart)
        self.assertFalse(wrong_way.has_counterpart)

    def test_get_counterpart_company_guards(self):
        """`_get_counterpart_company` refuses to create a counterpart when the
        picking is cancelled, the mode is invalid or a hook vetoes it."""
        self.company2.intercompany_picking_creation_mode = "in"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        # A hook can veto the counterpart creation.
        with mock.patch.object(
            type(picking), "_check_intercompany_company", return_value=False
        ):
            self.assertFalse(picking._get_counterpart_company("in"))
        # An invalid mode is rejected.
        with self.assertRaises(ValueError):
            picking._get_counterpart_company("invalid")
        # A cancelled picking never gets a counterpart.
        picking.action_cancel()
        self.assertFalse(picking._get_counterpart_company("in"))

    def test_counterpart_out_uses_type_source_location(self):
        shelf = self.env["stock.location"].create(
            {
                "name": "Shelf",
                "location_id": self.stock_location2.id,
                "company_id": self.company2.id,
            }
        )
        self.picking_type_out_company2.default_location_src_id = shelf
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        picking.action_create_counterpart()
        self.assertEqual(picking.intercompany_child_ids.location_id, shelf)

    def test_counterpart_without_operation_type(self):
        self.company2.intercompany_picking_creation_mode = "in"
        self.company2.intercompany_in_type_id = False
        self.env["stock.warehouse"].search(
            [("company_id", "=", self.company2.id)]
        ).active = False
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        with self.assertRaisesRegex(UserError, "No intercompany in operation type"):
            picking.button_validate()

    def test_finalize_skips_counterpart_line_without_origin(self):
        self.company2.intercompany_picking_creation_mode = "in"
        self.company2.intercompany_sync_qty_done = True
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()
        reception = picking.intercompany_child_ids.sudo()
        extra_line = self.env["stock.move.line"].create(
            {
                "location_id": reception.location_id.id,
                "location_dest_id": reception.location_dest_id.id,
                "product_id": self.product2.id,
                "product_uom_id": self.uom_unit.id,
                "quantity": 7.0,
                "picking_id": reception.id,
            }
        )
        picking._finalize_counterpart_picking(reception)
        self.assertEqual(extra_line.quantity, 7.0)
        self.assertEqual(
            (reception.move_line_ids - extra_line).quantity,
            picking.move_line_ids.quantity,
        )

    def test_counterpart_type_from_warehouse(self):
        self.company2.intercompany_picking_creation_mode = "in"
        self.company2.intercompany_in_type_id = False
        warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", self.company2.id)]
        )
        self.assertEqual(len(warehouse), 1)
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
        )
        picking.action_confirm()
        picking.button_validate()
        self.assertEqual(
            picking.intercompany_child_ids.picking_type_id, warehouse.in_type_id
        )

    def test_counterpart_in_backorder_drops_origin(self):
        self.company2.intercompany_picking_creation_mode = "in"
        customers = self.env.ref("stock.stock_location_customers")
        picking = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "picking_type_id": self.picking_type_out_company1.id,
                    "location_id": self.stock_location.id,
                    "location_dest_id": customers.id,
                    "move_ids": [
                        Command.create(
                            {
                                "name": self.product1.name,
                                "product_id": self.product1.id,
                                "product_uom_qty": 5.0,
                                "product_uom": self.uom_unit.id,
                                "company_id": self.company1.id,
                                "location_id": self.stock_location.id,
                                "location_dest_id": customers.id,
                            }
                        )
                    ],
                }
            )
        )
        picking.action_confirm()
        picking.move_ids.quantity = 5.0
        picking.button_validate()
        reception = picking.intercompany_child_ids.sudo()
        self.assertEqual(
            reception.move_ids.intercompany_origin_move_id, picking.move_ids
        )
        self.assertEqual(reception.move_ids.product_uom_qty, 5.0)
        reception.move_ids.quantity = 2.0
        Form.from_action(self.env, reception.button_validate()).save().process()
        self.assertEqual(reception.backorder_ids.move_ids.product_uom_qty, 3.0)
        self.assertFalse(reception.backorder_ids.move_ids.intercompany_origin_move_id)

    def test_counterpart_move_copy_drops_origin(self):
        self.company2.intercompany_picking_creation_mode = "out"
        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
        )
        picking.action_confirm()
        picking.action_create_counterpart()
        counterpart = picking.intercompany_child_ids.sudo()
        self.assertFalse(counterpart.move_ids.copy().intercompany_origin_move_id)
        self.assertFalse(counterpart.move_line_ids.copy().intercompany_origin_line_id)


class TestIntercompanySyncOptions(TestIntercompanyCommon):
    """Tests for the optional sync features: intercompany_sync_qty_done
    and intercompany_share_lot."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company2.intercompany_picking_creation_mode = "in"
        cls.product_serial = cls.env["product.product"].create(
            {
                "name": "Product Serial",
                "type": "consu",
                "is_storable": True,
                "tracking": "serial",
                "categ_id": cls.env.ref("product.product_category_all").id,
            }
        )
        cls.product_lot = cls.env["product.product"].create(
            {
                "name": "Product Lot",
                "type": "consu",
                "is_storable": True,
                "tracking": "lot",
                "categ_id": cls.env.ref("product.product_category_all").id,
            }
        )
        cls.lot_serial = (
            cls.env["stock.lot"]
            .sudo()
            .create(
                {
                    "name": "SN001",
                    "product_id": cls.product_serial.id,
                    "company_id": cls.company1.id,
                }
            )
        )
        cls.lot_tracked = (
            cls.env["stock.lot"]
            .sudo()
            .create(
                {
                    "name": "LOT001",
                    "product_id": cls.product_lot.id,
                    "company_id": cls.company1.id,
                }
            )
        )

    def _make_out_picking_with_lot(self, lot, product, qty=1.0):
        """Create a delivery from company1 to company2 with a specific lot."""
        custs_location = self.env.ref("stock.stock_location_customers")
        custs_location.sudo().company_id = False
        picking = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .with_user(self.user_demo)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "picking_type_id": self.picking_type_out_company1.id,
                    "location_id": self.stock_location.id,
                    "location_dest_id": custs_location.id,
                }
            )
        )
        self.env["stock.move.line"].create(
            {
                "location_id": self.stock_location.id,
                "location_dest_id": custs_location.id,
                "product_id": product.id,
                "product_uom_id": self.uom_unit.id,
                "quantity": qty,
                "lot_id": lot.id,
                "picking_id": picking.id,
            }
        )
        return picking

    def _assert_counterpart_lines_linked(self, picking, counterpart):
        self.assertEqual(
            counterpart.move_line_ids.intercompany_origin_line_id,
            picking.move_line_ids,
        )
        self.assertFalse(
            counterpart.move_line_ids.filtered(
                lambda line: not line.intercompany_origin_line_id
            )
        )

    def test_sync_qty_done_disabled(self):
        """Without intercompany_sync_qty_done, the counterpart move lines keep
        their own quantity (0 or whatever Odoo sets at confirmation)."""
        self.company2.intercompany_sync_qty_done = False

        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
            qty=5.0,
        )
        picking.action_confirm()
        picking.button_validate()

        counterpart = self._get_counterpart(picking)
        self._assert_counterpart_lines_linked(picking, counterpart)
        # Quantities on counterpart move lines must not be copied from origin.
        for cp_line in counterpart.move_line_ids:
            self.assertNotEqual(
                cp_line.quantity,
                cp_line.intercompany_origin_line_id.quantity,
                "quantity must NOT be synced when intercompany_sync_qty_done "
                "is False.",
            )

    def test_sync_qty_done_enabled(self):
        """With intercompany_sync_qty_done enabled, done quantities from the
        origin picking are copied to the counterpart move lines."""
        self.company2.intercompany_sync_qty_done = True

        picking = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_out_company1,
            self.stock_location,
            self.env.ref("stock.stock_location_customers"),
            qty=5.0,
        )
        picking.action_confirm()
        picking.button_validate()

        counterpart = self._get_counterpart(picking)
        self._assert_counterpart_lines_linked(picking, counterpart)
        for cp_line in counterpart.move_line_ids:
            self.assertEqual(
                cp_line.quantity,
                cp_line.intercompany_origin_line_id.quantity,
                "quantity must match origin when intercompany_sync_qty_done "
                "is True.",
            )

    def test_share_lot_disabled(self):
        """Without intercompany_share_lot, the lot keeps its company_id and
        is not shared; the counterpart move lines have no lot assigned, even
        when intercompany_sync_qty_done writes them."""
        self.company2.intercompany_share_lot = False
        self.company2.intercompany_sync_qty_done = True
        self.lot_serial.sudo().company_id = self.company1

        picking = self._make_out_picking_with_lot(self.lot_serial, self.product_serial)
        picking.action_confirm()
        picking.button_validate()

        # Lot must still belong to company1.
        self.assertEqual(self.lot_serial.sudo().company_id, self.company1)

        counterpart = self._get_counterpart(picking)
        self._assert_counterpart_lines_linked(picking, counterpart)
        for cp_line in counterpart.move_line_ids:
            self.assertNotEqual(
                cp_line.lot_id,
                self.lot_serial,
                "The same lot shouldn't be assigned on counterpart when share_lot "
                "is False.",
            )

    def test_share_lot_enabled_serial(self):
        """With intercompany_share_lot enabled, a serial-tracked lot is made
        company-independent (company_id=False) and assigned to the counterpart
        move line with the same lot record."""
        self.company2.intercompany_share_lot = True
        self.lot_serial.sudo().company_id = self.company1

        picking = self._make_out_picking_with_lot(self.lot_serial, self.product_serial)
        picking.action_confirm()
        picking.button_validate()

        # Lot must now be company-independent.
        self.assertFalse(
            self.lot_serial.sudo().company_id,
            "Lot must have company_id=False after share_lot.",
        )

        counterpart = self._get_counterpart(picking)
        cp_lines_with_lot = counterpart.move_line_ids.filtered("lot_id")
        self.assertEqual(len(cp_lines_with_lot), 1)
        self.assertEqual(
            cp_lines_with_lot.lot_id,
            self.lot_serial,
            "Counterpart must reference the same shared lot record.",
        )

    def test_share_lot_enabled_lot_tracking(self):
        """Same as test_share_lot_enabled_serial but for lot-tracked products."""
        self.company2.intercompany_share_lot = True
        self.lot_tracked.sudo().company_id = self.company1

        picking = self._make_out_picking_with_lot(
            self.lot_tracked, self.product_lot, qty=3.0
        )
        picking.action_confirm()
        picking.button_validate()

        self.assertFalse(self.lot_tracked.sudo().company_id)

        counterpart = self._get_counterpart(picking)
        cp_lines_with_lot = counterpart.move_line_ids.filtered("lot_id")
        self.assertTrue(cp_lines_with_lot)
        for cp_line in cp_lines_with_lot:
            self.assertEqual(cp_line.lot_id, self.lot_tracked)

    def test_share_lot_already_shared(self):
        """Calling _share_lot on an already-shared lot must be idempotent."""
        self.company2.intercompany_share_lot = True
        self.lot_serial.sudo().company_id = False  # already shared

        picking = self._make_out_picking_with_lot(self.lot_serial, self.product_serial)
        picking.action_confirm()
        picking.button_validate()

        self.assertFalse(self.lot_serial.sudo().company_id)
        counterpart = self._get_counterpart(picking)
        cp_lines_with_lot = counterpart.move_line_ids.filtered("lot_id")
        self.assertEqual(len(cp_lines_with_lot), 1)
        self.assertEqual(cp_lines_with_lot.lot_id, self.lot_serial)

    def _make_out_counterpart(self, product, qty):
        self.company2.intercompany_picking_creation_mode = "out"
        reception = self._make_picking(
            self.company1,
            self.company2.partner_id,
            self.picking_type_in_company1,
            self.env.ref("stock.stock_location_suppliers"),
            self.stock_location,
            product=product,
            qty=qty,
        )
        reception.action_confirm()
        reception.action_create_counterpart()
        return reception, reception.intercompany_child_ids.sudo()

    def _validate_without_backorder(self, picking):
        picking.with_context(
            skip_backorder=True, picking_ids_not_to_backorder=picking.ids
        ).button_validate()

    def test_out_counterpart_done_syncs_qty_back(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart(self.product1, 5.0)
        delivery.move_line_ids.quantity = 3.0
        self._validate_without_backorder(delivery)
        self.assertEqual(delivery.state, "done")
        self.assertNotEqual(reception.state, "done")
        self.assertEqual(sum(reception.move_line_ids.mapped("quantity")), 3.0)

    def test_out_counterpart_done_without_sync_qty(self):
        self.company2.intercompany_sync_qty_done = False
        reception, delivery = self._make_out_counterpart(self.product1, 5.0)
        delivery.move_line_ids.quantity = 3.0
        self._validate_without_backorder(delivery)
        self.assertEqual(sum(reception.move_line_ids.mapped("quantity")), 5.0)

    def test_out_counterpart_done_shares_lot_back(self):
        self.company2.intercompany_sync_qty_done = True
        self.company2.intercompany_share_lot = True
        reception, delivery = self._make_out_counterpart(self.product_lot, 3.0)
        lot = self._make_company2_lot()
        delivery.move_line_ids.write({"lot_id": lot.id, "quantity": 3.0})
        self._validate_without_backorder(delivery)
        self.assertEqual(delivery.state, "done")
        self.assertFalse(lot.company_id)
        self.assertEqual(reception.move_line_ids.lot_id, lot)
        self.assertEqual(sum(reception.move_line_ids.mapped("quantity")), 3.0)

    def test_out_counterpart_done_shares_lot_without_sync_qty(self):
        self.company2.intercompany_sync_qty_done = False
        self.company2.intercompany_share_lot = True
        reception, delivery = self._make_out_counterpart(self.product_lot, 3.0)
        lot = self._make_company2_lot()
        delivery.move_line_ids.write({"lot_id": lot.id, "quantity": 3.0})
        self._validate_without_backorder(delivery)
        self.assertFalse(lot.company_id)
        self.assertEqual(reception.move_line_ids.lot_id, lot)

    def test_out_counterpart_done_keeps_untracked_without_sync_qty(self):
        self.company2.intercompany_sync_qty_done = False
        self.company2.intercompany_share_lot = True
        reception, delivery = self._make_out_counterpart(self.product1, 5.0)
        delivery.move_line_ids.quantity = 3.0
        self._validate_without_backorder(delivery)
        self.assertEqual(delivery.state, "done")
        self.assertEqual(sum(reception.move_line_ids.mapped("quantity")), 5.0)

    def test_out_counterpart_done_does_not_share_lot_back(self):
        self.company2.intercompany_sync_qty_done = True
        self.company2.intercompany_share_lot = False
        reception, delivery = self._make_out_counterpart(self.product_lot, 3.0)
        lot = self._make_company2_lot()
        delivery.move_line_ids.write({"lot_id": lot.id, "quantity": 3.0})
        self._validate_without_backorder(delivery)
        self.assertEqual(lot.company_id, self.company2)
        self.assertEqual(sum(reception.move_line_ids.mapped("quantity")), 3.0)
        self.assertFalse(reception.move_line_ids.lot_id)

    def test_out_counterpart_done_skips_cancelled_origin_move(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_assigned_out_counterpart(
            {self.product1: 5.0, self.product2: 5.0}
        )
        delivery.move_ids.picked = True
        cancelled = reception.move_ids.filtered(
            lambda move: move.product_id == self.product2
        )
        cancelled._action_cancel()
        self.assertEqual(cancelled.state, "cancel")
        self._validate_without_backorder(delivery)
        self.assertEqual(delivery.state, "done")
        self.assertFalse(cancelled.move_line_ids)
        self.assertEqual((reception.move_ids - cancelled).quantity, 5.0)

    def _make_company2_lot(self):
        return (
            self.env["stock.lot"]
            .sudo()
            .create(
                {
                    "name": "LOTB",
                    "product_id": self.product_lot.id,
                    "company_id": self.company2.id,
                }
            )
        )

    def test_out_counterpart_keeps_one_move_per_origin_move(self):
        self.company2.intercompany_picking_creation_mode = "out"
        self.company2.intercompany_sync_qty_done = True
        reception = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "picking_type_id": self.picking_type_in_company1.id,
                    "location_id": self.env.ref("stock.stock_location_suppliers").id,
                    "location_dest_id": self.stock_location.id,
                    "move_ids": [
                        Command.create(
                            {
                                "name": self.product1.name,
                                "product_id": self.product1.id,
                                "product_uom_qty": qty,
                                "product_uom": self.uom_unit.id,
                                "price_unit": price,
                                "company_id": self.company1.id,
                                "location_id": self.env.ref(
                                    "stock.stock_location_suppliers"
                                ).id,
                                "location_dest_id": self.stock_location.id,
                            }
                        )
                        for qty, price in ((5.0, 10.0), (2.0, 20.0))
                    ],
                }
            )
        )
        reception.action_confirm()
        self.assertEqual(len(reception.move_ids), 2)
        reception.action_create_counterpart()
        delivery = reception.intercompany_child_ids.sudo()
        self.assertEqual(len(delivery.move_ids), 2)
        self.env["stock.quant"]._update_available_quantity(
            self.product1, self.stock_location2, 7.0
        )
        delivery.action_assign()
        delivery.move_ids.picked = True
        self._validate_without_backorder(delivery)
        self.assertEqual(
            sorted(reception.move_ids.mapped("quantity")),
            [2.0, 5.0],
        )

    def test_share_lot_name_used_in_destination_company(self):
        self.company2.intercompany_share_lot = True
        homonym = (
            self.env["stock.lot"]
            .sudo()
            .create(
                {
                    "name": self.lot_serial.name,
                    "product_id": self.product_serial.id,
                    "company_id": self.company2.id,
                }
            )
        )
        picking = self._make_out_picking_with_lot(self.lot_serial, self.product_serial)
        picking.action_confirm()
        picking.button_validate()
        self.assertEqual(self.lot_serial.sudo().company_id, self.company1)
        self.assertEqual(
            picking.intercompany_child_ids.sudo().move_line_ids.lot_id, homonym
        )

    def test_share_lot_name_used_in_third_company(self):
        self.company2.intercompany_share_lot = True
        company3 = self.env["res.company"].create({"name": "Company C"})
        self.env["stock.lot"].sudo().create(
            {
                "name": self.lot_serial.name,
                "product_id": self.product_serial.id,
                "company_id": company3.id,
            }
        )
        picking = self._make_out_picking_with_lot(self.lot_serial, self.product_serial)
        picking.action_confirm()
        picking.button_validate()
        cp_lot = picking.intercompany_child_ids.sudo().move_line_ids.lot_id
        self.assertEqual(cp_lot.name, self.lot_serial.name)
        self.assertEqual(cp_lot.company_id, self.company2)

    def _make_assigned_out_counterpart(self, demands):
        self.company2.intercompany_picking_creation_mode = "out"
        suppliers = self.env.ref("stock.stock_location_suppliers")
        reception = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "picking_type_id": self.picking_type_in_company1.id,
                    "location_id": suppliers.id,
                    "location_dest_id": self.stock_location.id,
                    "move_ids": [
                        Command.create(
                            {
                                "name": product.name,
                                "product_id": product.id,
                                "product_uom_qty": qty,
                                "product_uom": self.uom_unit.id,
                                "company_id": self.company1.id,
                                "location_id": suppliers.id,
                                "location_dest_id": self.stock_location.id,
                            }
                        )
                        for product, qty in demands.items()
                    ],
                }
            )
        )
        reception.action_confirm()
        reception.action_create_counterpart()
        delivery = reception.intercompany_child_ids.sudo()
        for product, qty in demands.items():
            self.env["stock.quant"]._update_available_quantity(
                product, self.stock_location2, qty
            )
        delivery.action_assign()
        return reception, delivery

    def _make_out_counterpart_with_backorder(self, demands, delivered, user=None):
        reception, delivery = self._make_assigned_out_counterpart(demands)
        for move in delivery.move_ids:
            move.quantity = delivered[move.product_id]
        delivery.move_ids.picked = True
        delivery = delivery.with_user(user or self.env.user)
        Form.from_action(delivery.env, delivery.button_validate()).save().process()
        return reception, delivery.sudo()

    def test_out_counterpart_backorder_splits_reception(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0}, {self.product1: 3.0}
        )
        delivery_backorder = delivery.backorder_ids
        reception_backorder = reception.backorder_ids
        self.assertEqual(reception.move_ids.product_uom_qty, 3.0)
        self.assertEqual(reception.move_ids.quantity, 3.0)
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 2.0)
        self.assertEqual(delivery_backorder.intercompany_parent_id, reception_backorder)
        self.assertEqual(
            delivery_backorder.move_ids.intercompany_origin_move_id,
            reception_backorder.move_ids,
        )
        self.assertFalse(self.env["stock.picking"]._remaining_out_counterpart_picking())

    def test_out_counterpart_backorder_end_to_end(self):
        self.company1.intercompany_picking_creation_mode = "in"
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0}, {self.product1: 3.0}
        )
        delivery_backorder = delivery.backorder_ids
        reception_backorder = reception.backorder_ids
        delivery_backorder.move_ids.quantity = 2.0
        delivery_backorder.move_ids.picked = True
        with RecordCapturer(self.env["stock.picking"].sudo(), []) as capture:
            delivery_backorder.button_validate()
            reception.move_ids.picked = True
            reception.button_validate()
            reception_backorder.move_ids.picked = True
            reception_backorder.button_validate()
        self.assertFalse(capture.records)
        self.assertEqual(reception_backorder.move_ids.quantity, 2.0)
        self.assertEqual(
            (reception | reception_backorder).mapped("state"), ["done", "done"]
        )

    def test_out_counterpart_backorder_only_incomplete_moves(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0, self.product2: 4.0},
            {self.product1: 3.0, self.product2: 4.0},
        )
        reception_backorder = reception.backorder_ids
        self.assertEqual(reception_backorder.move_ids.product_id, self.product1)
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 2.0)
        self.assertEqual(
            sorted(reception.move_ids.mapped("product_uom_qty")), [3.0, 4.0]
        )
        self.assertEqual(
            delivery.backorder_ids.move_ids.intercompany_origin_move_id,
            reception_backorder.move_ids,
        )

    def test_out_counterpart_backorder_of_unpicked_move_with_sync_qty(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0, self.product2: 4.0},
            {self.product1: 5.0, self.product2: 0.0},
        )
        reception_backorder = reception.backorder_ids
        self.assertEqual(reception.move_ids.product_id, self.product1)
        self.assertEqual(reception_backorder.move_ids.product_id, self.product2)
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 4.0)
        self.assertEqual(
            delivery.backorder_ids.intercompany_parent_id, reception_backorder
        )

    def test_out_counterpart_backorder_of_unpicked_move(self):
        self.company2.intercompany_sync_qty_done = False
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0, self.product2: 4.0},
            {self.product1: 5.0, self.product2: 0.0},
        )
        self.assertFalse(delivery.backorder_ids.intercompany_parent_id)
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 5.0, self.product2: 0.0}
        )
        self.assertEqual(reception.move_ids.product_id, self.product1)
        self.assertEqual(reception_backorder.move_ids.product_id, self.product2)
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 4.0)
        self.assertEqual(
            delivery.backorder_ids.intercompany_parent_id, reception_backorder
        )
        self.assertFalse(delivery.backorder_ids.backorder_ids)

    def test_out_counterpart_backorder_by_delivery_company_user(self):
        self.company2.intercompany_sync_qty_done = True
        stock_user_b = new_test_user(
            self.env,
            login="stock_user_b",
            groups="stock.group_stock_user",
            company_id=self.company2.id,
            company_ids=[Command.set(self.company2.ids)],
        )
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0}, {self.product1: 3.0}, user=stock_user_b
        )
        with self.assertRaises(AccessError):
            reception.with_user(stock_user_b).read(["state"])
        self.assertEqual(
            delivery.backorder_ids.intercompany_parent_id, reception.backorder_ids
        )

    def test_out_counterpart_chained_backorders(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0}, {self.product1: 3.0}
        )
        delivery_backorder = delivery.backorder_ids
        delivery_backorder.move_ids.quantity = 1.0
        delivery_backorder.move_ids.picked = True
        Form.from_action(
            self.env, delivery_backorder.button_validate()
        ).save().process()
        reception_backorder = reception.backorder_ids
        self.assertEqual(reception_backorder.move_ids.quantity, 1.0)
        self.assertEqual(
            reception_backorder.backorder_ids.move_ids.product_uom_qty, 1.0
        )
        self.assertEqual(
            delivery_backorder.backorder_ids.intercompany_parent_id,
            reception_backorder.backorder_ids,
        )

    def _receive_with_backorder(self, reception, received, user=None):
        for move in reception.move_ids:
            move.quantity = received[move.product_id]
        reception.move_ids.picked = True
        reception = reception.with_user(user or self.env.user)
        Form.from_action(reception.env, reception.button_validate()).save().process()
        return reception.backorder_ids

    def test_reception_backorder_splits_delivery(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_assigned_out_counterpart({self.product1: 5.0})
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 3.0}
        )
        delivery_backorder = delivery.backorder_ids
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 2.0)
        self.assertEqual(delivery.state, "assigned")
        self.assertEqual(delivery.move_ids.product_uom_qty, 3.0)
        self.assertEqual(delivery.move_ids.quantity, 3.0)
        self.assertEqual(delivery_backorder.move_ids.product_uom_qty, 2.0)
        self.assertEqual(delivery_backorder.intercompany_parent_id, reception_backorder)
        self.assertEqual(
            delivery_backorder.move_ids.intercompany_origin_move_id,
            reception_backorder.move_ids,
        )
        self.assertFalse(self.env["stock.picking"]._remaining_out_counterpart_picking())

    def test_reception_backorder_end_to_end(self):
        self.company1.intercompany_picking_creation_mode = "in"
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_assigned_out_counterpart({self.product1: 5.0})
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 3.0}
        )
        delivery_backorder = delivery.backorder_ids
        with RecordCapturer(self.env["stock.picking"].sudo(), []) as capture:
            (delivery | delivery_backorder).move_ids.picked = True
            delivery.button_validate()
            delivery_backorder.button_validate()
            reception_backorder.move_ids.picked = True
            reception_backorder.button_validate()
        self.assertFalse(capture.records)
        self.assertEqual(reception_backorder.move_ids.quantity, 2.0)
        self.assertEqual(
            (delivery | delivery_backorder | reception_backorder).mapped("state"),
            ["done", "done", "done"],
        )

    def test_reception_backorder_splits_only_open_delivery_moves(self):
        self.company2.intercompany_sync_qty_done = True
        self.env["stock.quant"]._update_available_quantity(
            self.product3, self.stock_location2, 2.0
        )
        reception, delivery = self._make_assigned_out_counterpart(
            {self.product1: 5.0, self.product2: 4.0, self.product3: 2.0}
        )
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 3.0, self.product2: 4.0, self.product3: 0.0}
        )
        delivery_backorder = delivery.backorder_ids
        self.assertEqual(
            {move.product_id: move.product_uom_qty for move in delivery.move_ids},
            {self.product1: 3.0, self.product2: 4.0},
        )
        self.assertEqual(
            {
                move.product_id: move.product_uom_qty
                for move in delivery_backorder.move_ids
            },
            {self.product1: 2.0, self.product3: 2.0},
        )
        self.assertEqual(
            delivery_backorder.move_ids.intercompany_origin_move_id,
            reception_backorder.move_ids,
        )
        self.assertEqual(delivery_backorder.intercompany_parent_id, reception_backorder)

    def test_reception_without_backorder_keeps_delivery(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_assigned_out_counterpart({self.product1: 5.0})
        reception.move_ids.quantity = 3.0
        reception.move_ids.picked = True
        self._validate_without_backorder(reception)
        self.assertEqual(delivery.move_ids.product_uom_qty, 5.0)
        self.assertFalse(delivery.backorder_ids)

    def test_reception_backorder_by_reception_company_user(self):
        self.company2.intercompany_sync_qty_done = True
        stock_user_a = new_test_user(
            self.env,
            login="stock_user_a",
            groups="stock.group_stock_user",
            company_id=self.company1.id,
            company_ids=[Command.set(self.company1.ids)],
        )
        reception, delivery = self._make_assigned_out_counterpart({self.product1: 5.0})
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 3.0}, user=stock_user_a
        )
        with self.assertRaises(AccessError):
            delivery.with_user(stock_user_a).read(["state"])
        self.assertEqual(delivery.move_ids.quantity, 3.0)
        self.assertEqual(
            delivery.backorder_ids.intercompany_parent_id, reception_backorder
        )

    def _make_out_counterpart_with_two_moves(self):
        reception, delivery = self._make_assigned_out_counterpart({self.product1: 5.0})
        second_move = self.env["stock.move"].create(delivery.move_ids._split(2.0))
        second_move._action_confirm(merge=False)
        delivery.move_ids._reserve_demand_only()
        self.assertEqual(
            delivery.move_ids.intercompany_origin_move_id, reception.move_ids
        )
        return reception, delivery

    def test_reception_backorder_splits_second_delivery_move(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_two_moves()
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 4.0}
        )
        self.assertEqual(
            sorted(delivery.move_ids.mapped("product_uom_qty")), [1.0, 3.0]
        )
        self.assertEqual(delivery.backorder_ids.move_ids.product_uom_qty, 1.0)
        self.assertEqual(
            delivery.backorder_ids.move_ids.intercompany_origin_move_id,
            reception_backorder.move_ids,
        )

    def test_reception_backorder_moves_whole_delivery_move(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_out_counterpart_with_two_moves()
        self._receive_with_backorder(reception, {self.product1: 1.0})
        self.assertEqual(delivery.move_ids.product_uom_qty, 1.0)
        self.assertEqual(
            sorted(delivery.backorder_ids.move_ids.mapped("product_uom_qty")),
            [2.0, 2.0],
        )

    def test_delivery_backorder_without_sync_qty_linked_on_reception(self):
        self.company2.intercompany_sync_qty_done = False
        reception, delivery = self._make_out_counterpart_with_backorder(
            {self.product1: 5.0}, {self.product1: 3.0}
        )
        delivery_backorder = delivery.backorder_ids
        self.assertFalse(reception.backorder_ids)
        self.assertEqual(reception.move_ids.product_uom_qty, 5.0)
        self.assertFalse(delivery_backorder.intercompany_parent_id)
        reception_backorder = self._receive_with_backorder(
            reception, {self.product1: 4.0}
        )
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 1.0)
        self.assertEqual(delivery_backorder.move_ids.product_uom_qty, 2.0)
        self.assertEqual(delivery_backorder.intercompany_parent_id, reception_backorder)
        self.assertEqual(
            delivery_backorder.move_ids.intercompany_origin_move_id,
            reception_backorder.move_ids,
        )

    def test_reception_split_transfer_splits_delivery(self):
        self.company2.intercompany_sync_qty_done = True
        reception, delivery = self._make_assigned_out_counterpart({self.product1: 5.0})
        reception.move_ids.quantity = 3.0
        reception.action_split_transfer()
        reception_backorder = reception.backorder_ids
        self.assertEqual(reception_backorder.move_ids.product_uom_qty, 2.0)
        self.assertEqual(delivery.move_ids.product_uom_qty, 3.0)
        self.assertEqual(
            delivery.backorder_ids.intercompany_parent_id, reception_backorder
        )
        self.assertFalse(self.env["stock.picking"]._remaining_out_counterpart_picking())

    def test_reception_remainder_below_product_rounding(self):
        self.company2.intercompany_picking_creation_mode = "out"
        category = self.env["uom.category"].create({"name": "Whole units"})
        whole_unit = self.env["uom.uom"].create(
            {
                "name": "Whole unit",
                "category_id": category.id,
                "uom_type": "reference",
                "rounding": 1.0,
            }
        )
        tenth = self.env["uom.uom"].create(
            {
                "name": "Tenth",
                "category_id": category.id,
                "uom_type": "smaller",
                "factor": 10.0,
                "rounding": 1.0,
            }
        )
        product = self.env["product.product"].create(
            {
                "name": "Whole product",
                "is_storable": True,
                "uom_id": whole_unit.id,
                "uom_po_id": whole_unit.id,
            }
        )
        suppliers = self.env.ref("stock.stock_location_suppliers")
        reception = (
            self.env["stock.picking"]
            .with_context(default_company_id=self.company1.id)
            .create(
                {
                    "partner_id": self.company2.partner_id.id,
                    "picking_type_id": self.picking_type_in_company1.id,
                    "location_id": suppliers.id,
                    "location_dest_id": self.stock_location.id,
                    "move_ids": [
                        Command.create(
                            {
                                "name": product.name,
                                "product_id": product.id,
                                "product_uom_qty": 50.0,
                                "product_uom": tenth.id,
                                "company_id": self.company1.id,
                                "location_id": suppliers.id,
                                "location_dest_id": self.stock_location.id,
                            }
                        )
                    ],
                }
            )
        )
        reception.action_confirm()
        reception.action_create_counterpart()
        delivery = reception.intercompany_child_ids.sudo()
        self.assertFalse(self._receive_with_backorder(reception, {product: 46.0}))
        self.assertEqual(reception.state, "done")
        self.assertEqual(delivery.move_ids.product_uom_qty, 50.0)
        self.assertFalse(delivery.backorder_ids)
