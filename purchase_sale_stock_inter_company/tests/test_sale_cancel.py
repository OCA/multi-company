# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command

from .common import TestPurchaseSaleStockInterCompanyCommon


class TestSaleCancel(TestPurchaseSaleStockInterCompanyCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a.cancel_intercompany_purchase = True
        cls.storable_product = cls.env["product.product"].create(
            {"name": "Storable Product", "is_storable": True}
        )
        cls.buy_rule = cls._buy_from(cls.partner_company_b, cls.warehouse_a)

    @classmethod
    def _buy_from(cls, vendor, warehouse):
        """Buy the product from the vendor for the customers of the warehouse."""
        company = warehouse.company_id
        customers = cls.env.ref("stock.stock_location_customers")
        route = cls.env["stock.route"].create(
            {
                "name": "Buy",
                "company_id": company.id,
                "rule_ids": [
                    Command.create(
                        {
                            "name": "Buy",
                            "action": "buy",
                            "picking_type_id": warehouse.in_type_id.id,
                            "location_dest_id": customers.id,
                            "company_id": company.id,
                        }
                    )
                ],
            }
        )
        cls.storable_product.write(
            {
                "route_ids": [Command.link(route.id)],
                "seller_ids": [
                    Command.create({"partner_id": vendor.id, "company_id": company.id})
                ],
            }
        )
        return route.rule_ids

    def _create_sale_order(self):
        sale_order = self.env["sale.order"].create(
            {
                "company_id": self.company_a.id,
                "partner_id": self.env["res.partner"].create({"name": "Customer"}).id,
                "order_line": [
                    Command.create(
                        {"product_id": self.storable_product.id, "product_uom_qty": 3}
                    )
                ],
            }
        )
        sale_order.action_confirm()
        return sale_order

    def _approve_purchase(self, sale_orders):
        purchase_order = sale_orders._get_purchase_orders()
        return purchase_order, self._approve_po(purchase_order)

    def _validate(self, picking):
        picking.move_ids.quantity = picking.move_ids.product_uom_qty
        picking.move_ids.picked = True
        picking.button_validate()

    def test_cancel_before_shipping_cancels_purchase_and_mirror_sale(self):
        sale_order = self._create_sale_order()
        purchase_order, mirror_sale_order = self._approve_purchase(sale_order)
        sale_order._action_cancel()
        self.assertEqual(purchase_order.state, "cancel")
        self.assertEqual(mirror_sale_order.state, "cancel")
        self.assertEqual(mirror_sale_order.picking_ids.state, "cancel")

    def test_cancel_without_option_keeps_purchase(self):
        self.company_a.cancel_intercompany_purchase = False
        sale_order = self._create_sale_order()
        purchase_order, mirror_sale_order = self._approve_purchase(sale_order)
        sale_order._action_cancel()
        self.assertEqual(purchase_order.state, "purchase")
        self.assertEqual(mirror_sale_order.state, "sale")

    def test_received_purchase_is_kept(self):
        sale_order = self._create_sale_order()
        purchase_order, mirror_sale_order = self._approve_purchase(sale_order)
        self._validate(purchase_order.picking_ids)
        sale_order._action_cancel()
        self.assertEqual(purchase_order.state, "purchase")
        self.assertEqual(mirror_sale_order.state, "sale")

    def test_delivered_mirror_sale_keeps_purchase(self):
        sale_order = self._create_sale_order()
        purchase_order, mirror_sale_order = self._approve_purchase(sale_order)
        delivery = mirror_sale_order.picking_ids
        self.env["stock.quant"]._update_available_quantity(
            self.storable_product, delivery.location_id, 3
        )
        delivery.action_assign()
        self._validate(delivery)
        sale_order._action_cancel()
        self.assertEqual(purchase_order.state, "purchase")
        self.assertEqual(mirror_sale_order.state, "sale")

    def test_purchase_serving_another_sale_is_kept(self):
        # Purchases of several sales merge only without procurement group
        self.buy_rule.group_propagation_option = "none"
        sale_order = self._create_sale_order()
        other_sale_order = self._create_sale_order()
        purchase_order, mirror_sale_order = self._approve_purchase(
            sale_order | other_sale_order
        )
        sale_order._action_cancel()
        self.assertEqual(purchase_order.state, "purchase")
        self.assertEqual(mirror_sale_order.state, "sale")

    def test_cancel_goes_down_two_levels(self):
        self.company_a.so_from_po = True
        self.company_a.intercompany_sale_user_id = self.user_company_a
        self.company_b.cancel_intercompany_purchase = True
        self._buy_from(self.partner_company_a, self.warehouse_c)
        sale_order = self._create_sale_order()
        purchase_order, mirror_sale_order = self._approve_purchase(sale_order)
        second_purchase_order = mirror_sale_order.sudo()._get_purchase_orders()
        second_purchase_order.with_user(self.user_company_b).button_approve()
        second_mirror_sale_order = second_purchase_order.intercompany_sale_order_id
        sale_order._action_cancel()
        self.assertEqual(purchase_order.state, "cancel")
        self.assertEqual(second_purchase_order.state, "cancel")
        self.assertEqual(second_mirror_sale_order.state, "cancel")
