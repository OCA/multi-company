# Copyright 2026 360ERP (<https://www.360erp.com>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """company_id of bank accounts is now computed from the partner's
    companies. Odoo doesn't recompute an existing stored field when its
    definition changes, so recompute it for the existing accounts."""
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    banks = env["res.partner.bank"].with_context(active_test=False).search([])
    env.add_to_compute(banks._fields["company_id"], banks)
    env.flush_all()
