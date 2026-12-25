# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT


class TestPurchaseOrderLineDisplaySupplierStock(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        cls.main_company = cls.env.ref("base.main_company")
        cls.supplier_company = cls.env["res.company"].create({"name": "Supplier Co"})
        cls.supplier_warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.supplier_company.id)], limit=1
        )
        cls.supplier_warehouse.display_stock_on_sol = True
        cls.product = cls.env["product.product"].create(
            {
                "name": "Test Product",
                "type": "consu",
                "is_storable": True,
            }
        )
        cls.supplier_stock = 30
        cls.env["stock.quant"]._update_available_quantity(
            cls.product,
            cls.supplier_warehouse.lot_stock_id,
            cls.supplier_stock,
        )
        cls.purchase_order = cls.env["purchase.order"].create(
            {
                "partner_id": cls.supplier_company.partner_id.id,
                "company_id": cls.main_company.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": cls.product.id,
                            "name": "Test Product",
                            "product_qty": 1,
                            "product_uom": cls.product.uom_id.id,
                            "date_planned": fields.Datetime.now(),
                            "price_unit": 10,
                        },
                    )
                ],
            }
        )
        cls.line = cls.purchase_order.order_line
        cls.purchase_user = new_test_user(
            cls.env,
            login="purchase_user",
            groups="purchase.group_purchase_user",
            company_id=cls.main_company.id,
            company_ids=[cls.main_company.id],
        )

    def _create_incoming_move(self, name, date, qty=5, warehouse=None):
        warehouse = warehouse or self.supplier_warehouse
        return self.env["stock.move"].create(
            {
                "name": name,
                "product_id": self.product.id,
                "product_uom": self.product.uom_id.id,
                "product_uom_qty": qty,
                "location_id": self.env.ref("stock.stock_location_suppliers").id,
                "location_dest_id": warehouse.lot_stock_id.id,
                "company_id": self.supplier_company.id,
                "date": date,
            }
        )

    def _set_supplier_stock(self, qty):
        self.env["stock.quant"]._update_available_quantity(
            self.product,
            self.supplier_warehouse.lot_stock_id,
            qty - self.supplier_stock,
        )
        self.line.invalidate_recordset()

    def test_supplier_stock_from_intercompany_supplier(self):
        self.assertTrue(self.line.display_qty_supplier_widget)
        self.assertFalse(self.line.qty_supplier_issue)
        self.assertEqual(30.0, self.line.qty_supplier_widget_data["qty"])

    def test_purchase_user_sees_supplier_stock(self):
        with self.assertRaises(AccessError):
            self.supplier_warehouse.with_user(self.purchase_user).check_access("read")
        line = self.line.with_user(self.purchase_user)
        line.invalidate_recordset()
        self.assertEqual(30.0, line.qty_supplier_widget_data["qty"])

    def test_purchase_user_sees_supplier_replenishment_date(self):
        self._set_supplier_stock(0)
        self._create_incoming_move("Incoming", "2026-09-01 08:00:00")._action_confirm()
        line = self.line.with_user(self.purchase_user)
        line.invalidate_recordset()
        self.assertEqual("2026-09-01", line.qty_supplier_widget_data["date"])

    def test_supplier_stock_summed_over_warehouses(self):
        warehouse_2 = self.env["stock.warehouse"].create(
            {
                "name": "Supplier WH2",
                "code": "VWH2",
                "company_id": self.supplier_company.id,
                "display_stock_on_sol": True,
            }
        )
        self.env["stock.quant"]._update_available_quantity(
            self.product,
            warehouse_2.lot_stock_id,
            12,
        )
        self.assertEqual(42.0, self.line.qty_supplier_widget_data["qty"])

    def test_lines_of_two_supplier_companies(self):
        other_company = self.env["res.company"].create({"name": "Other Supplier Co"})
        other_warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", other_company.id)], limit=1
        )
        other_warehouse.display_stock_on_sol = True
        self.env["stock.quant"]._update_available_quantity(
            self.product, other_warehouse.lot_stock_id, 7
        )
        other_order = self.purchase_order.copy(
            {"partner_id": other_company.partner_id.id}
        )
        lines = self.line | other_order.order_line
        lines.invalidate_recordset()
        self.assertEqual(
            [("Supplier Co", 30.0), ("Other Supplier Co", 7.0)],
            [
                (data["supplier_name"], data["qty"])
                for data in lines.mapped("qty_supplier_widget_data")
            ],
        )

    def test_supplier_stock_restricted_to_display_locations(self):
        shelf = self.env["stock.location"].create(
            {
                "name": "Shelf",
                "location_id": self.supplier_warehouse.lot_stock_id.id,
                "company_id": self.supplier_company.id,
            }
        )
        self.env["stock.quant"]._update_available_quantity(self.product, shelf, 4)
        self.supplier_warehouse.display_stock_location_ids = shelf
        self.line.invalidate_recordset()
        self.assertEqual(4.0, self.line.qty_supplier_widget_data["qty"])

    def test_no_widget_when_supplier_not_a_company(self):
        self.purchase_order.partner_id = self.env["res.partner"].create(
            {"name": "External Supplier"}
        )
        self.assertFalse(self.line.display_qty_supplier_widget)
        self.assertFalse(self.line.qty_supplier_issue)
        self.assertFalse(self.line.qty_supplier_widget_data)

    def test_no_widget_without_flagged_warehouse(self):
        self.supplier_warehouse.display_stock_on_sol = False
        self.line.invalidate_recordset()
        self.assertFalse(self.line.display_qty_supplier_widget)
        self.assertFalse(self.line.qty_supplier_issue)

    def test_no_widget_for_non_storable_product(self):
        consumable = self.env["product.product"].create(
            {"name": "Consumable", "type": "consu"}
        )
        self.line.product_id = consumable
        self.assertFalse(self.line.display_qty_supplier_widget)
        self.assertFalse(self.line.qty_supplier_issue)

    def test_issue_when_stock_is_zero(self):
        self._set_supplier_stock(0)
        self.assertTrue(self.line.display_qty_supplier_widget)
        self.assertTrue(self.line.qty_supplier_issue)

    def test_issue_when_stock_is_negative(self):
        self._set_supplier_stock(-10)
        self.assertTrue(self.line.qty_supplier_issue)
        self.assertEqual(-10.0, self.line.qty_supplier_widget_data["qty"])

    def test_replenishment_date_shown_when_no_stock(self):
        self._set_supplier_stock(0)
        move_late = self._create_incoming_move("R1", "2026-10-10 08:00:00")
        move_early = self._create_incoming_move("R2", "2026-09-01 08:00:00")
        (move_late | move_early).sudo()._action_confirm()
        self.line.invalidate_recordset(fnames=["qty_supplier_widget_data"])
        self.assertEqual("2026-09-01", self.line.qty_supplier_widget_data["date"])

    def test_replenishment_date_in_user_timezone(self):
        self._set_supplier_stock(0)
        move = self._create_incoming_move("Evening", "2026-09-01 20:00:00")
        move.sudo()._action_confirm()
        line = self.line.with_context(tz="Pacific/Auckland")
        line.invalidate_recordset(fnames=["qty_supplier_widget_data"])
        self.assertEqual("2026-09-02", line.qty_supplier_widget_data["date"])

    def test_replenishment_date_ignores_unflagged_warehouses(self):
        self._set_supplier_stock(0)
        hidden_warehouse = self.env["stock.warehouse"].create(
            {
                "name": "Supplier hidden WH",
                "code": "VHWH",
                "company_id": self.supplier_company.id,
            }
        )
        move = self._create_incoming_move(
            "Hidden", "2026-09-01 08:00:00", warehouse=hidden_warehouse
        )
        move.sudo()._action_confirm()
        self.line.invalidate_recordset(fnames=["qty_supplier_widget_data"])
        self.assertFalse(self.line.qty_supplier_widget_data["date"])

    def test_stock_takes_precedence_over_replenishment_date(self):
        move = self._create_incoming_move("Incoming", "2026-09-01 08:00:00")
        move.sudo()._action_confirm()
        self.line.invalidate_recordset(fnames=["qty_supplier_widget_data"])
        self.assertEqual(30.0, self.line.qty_supplier_widget_data["qty"])
        self.assertFalse(self.line.qty_supplier_widget_data["date"])
