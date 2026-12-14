# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Inter Company Purchase to Sale Order Auto Cancel",
    "summary": "Keep the inter-company purchase of a cancelled sale once delivered",
    "version": "18.0.1.0.0",
    "category": "Purchase Management",
    "website": "https://github.com/OCA/multi-company",
    "author": "ACSONE SA/NV, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "installable": True,
    "auto_install": True,
    "depends": [
        "purchase_sale_stock_inter_company",
        "sale_purchase_stock_auto_cancel",
    ],
}
