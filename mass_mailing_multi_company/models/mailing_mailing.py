# Copyright 2024 ForgeFlow S.L.
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.fields import Domain


class MassMailing(models.Model):
    _inherit = "mailing.mailing"

    company_id = fields.Many2one("res.company")

    @api.depends("company_id")
    def _compute_recipients_count(self):
        return super()._compute_recipients_count()

    def _get_recipients_domain(self):
        domain = Domain(super()._get_recipients_domain())
        if (
            self.company_id
            and "company_id" in self.env[self.mailing_model_real]._fields
        ):
            domain &= Domain("company_id", "in", [self.company_id.id, False])
        return domain
