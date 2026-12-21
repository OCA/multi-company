# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from collections import defaultdict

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

    @api.depends("product_id", "order_id.partner_id")
    def _compute_qty_supplier_widget(self):
        self.display_qty_supplier_widget = False
        self.qty_supplier_issue = False
        self.qty_supplier_widget_data = False
        storable_lines = self.filtered("product_id.is_storable")
        company_by_partner = storable_lines._get_supplier_company_by_partner()
        lines_by_company = defaultdict(lambda: self.browse())
        for line in storable_lines:
            partner = line.order_id.partner_id.commercial_partner_id
            if partner in company_by_partner:
                lines_by_company[company_by_partner[partner]] |= line
        for company, lines in lines_by_company.items():
            lines._set_qty_supplier_widget(company)

    def _get_supplier_company_by_partner(self):
        # sudo: the buyer is usually not allowed in the supplier company
        companies = (
            self.env["res.company"]
            .sudo()
            .search(
                [
                    (
                        "partner_id",
                        "in",
                        self.order_id.partner_id.commercial_partner_id.ids,
                    )
                ]
            )
        )
        return {company.partner_id: company for company in companies}

    def _set_qty_supplier_widget(self, company):
        # sudo: the buyer is usually not allowed in the supplier company; only
        # the stock of its warehouses flagged display_stock_on_sol is read
        sale_line = self.env["sale.order.line"].sudo().with_company(company)
        warehouses = sale_line._get_qty_by_warehouse_warehouses(company)
        if not warehouses:
            return
        qty_by_product = sale_line._get_products_qty_by_warehouse(
            self.product_id.with_env(sale_line.env),
            warehouses,
            sale_line._get_qty_by_warehouse_stock_field(),
        )
        qty_by_line = {
            line: sum(row["qty"] for row in qty_by_product[line.product_id.id].values())
            for line in self
        }
        issue_lines = self.filtered(
            lambda line: float_compare(
                qty_by_line[line],
                0,
                precision_rounding=line.product_id.uom_id.rounding,
            )
            <= 0
        )
        date_by_product = issue_lines._get_supplier_replenishment_date_by_product(
            company, warehouses
        )
        for line in self:
            line.display_qty_supplier_widget = True
            line.qty_supplier_issue = line in issue_lines
            line.qty_supplier_widget_data = {
                "vendor_name": company.display_name,
                "qty": qty_by_line[line],
                "date": fields.Date.to_string(date_by_product.get(line.product_id.id)),
            }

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
