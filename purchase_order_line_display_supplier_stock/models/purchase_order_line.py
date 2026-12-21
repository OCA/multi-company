# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.tools import float_compare


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    display_qty_supplier_widget = fields.Boolean(
        compute="_compute_qty_supplier_widget",
    )
    qty_supplier_issue = fields.Boolean(
        compute="_compute_qty_supplier_widget",
    )
    qty_supplier_widget_data = fields.Binary(
        compute="_compute_qty_supplier_widget",
    )

    def _get_supplier_company(self):
        self.ensure_one()
        partner = self.order_id.partner_id
        if not self.product_id or not partner:
            return self.env["res.company"].browse()
        # sudo: the buyer is usually not allowed in the supplier company
        return (
            self.env["res.company"]
            .sudo()
            .search(
                [("partner_id", "=", partner.commercial_partner_id.id)],
                limit=1,
            )
        )

    def _get_supplier_replenishment_date_by_product(self, company, warehouses):
        # sudo: the moves belong to the supplier company, limited to its
        # flagged warehouses
        groups = (
            self.env["stock.move"]
            .sudo()
            ._read_group(
                [
                    ("product_id", "in", self.product_id.ids),
                    ("company_id", "=", company.id),
                    ("location_id.usage", "!=", "internal"),
                    ("location_dest_id.usage", "=", "internal"),
                    ("location_dest_id", "child_of", warehouses.view_location_id.ids),
                    (
                        "state",
                        "in",
                        ["confirmed", "waiting", "assigned", "partially_available"],
                    ),
                ],
                groupby=["product_id"],
                aggregates=["date:min"],
            )
        )
        return {
            product.id: fields.Date.context_today(self, date)
            for product, date in groups
        }

    @api.depends("product_id", "order_id.partner_id")
    def _compute_qty_supplier_widget(self):
        stock_field = self.env["sale.order.line"]._get_qty_by_warehouse_stock_field()
        for line in self:
            res = {}
            total = 0
            issue = False
            vendor_company = line._get_supplier_company()
            product = line.product_id
            # sudo: the buyer is usually not allowed in the supplier company;
            # only the stock of its warehouses flagged display_stock_on_sol is read
            sale_line = self.env["sale.order.line"].sudo().with_company(vendor_company)
            warehouses = sale_line._get_qty_by_warehouse_warehouses(vendor_company)
            line.display_qty_supplier_widget = bool(
                product.type == "consu" and product.is_storable and warehouses
            )
            if line.display_qty_supplier_widget:
                qty_by_warehouse = sale_line._get_products_qty_by_warehouse(
                    product.with_env(sale_line.env), warehouses, stock_field
                )[product.id]
                total = sum(row["qty"] for row in qty_by_warehouse.values())
                issue = (
                    float_compare(total, 0, precision_rounding=product.uom_id.rounding)
                    <= 0
                )
                date = (
                    line._get_supplier_replenishment_date_by_product(
                        vendor_company, warehouses
                    ).get(product.id)
                    if issue
                    else False
                )
                res = {
                    "vendor_name": vendor_company.display_name,
                    "qty": total,
                    "date": fields.Date.to_string(date),
                }
            line.qty_supplier_issue = issue
            line.qty_supplier_widget_data = res
