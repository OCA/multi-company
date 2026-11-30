# Copyright 2026 XXP LLC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, api, models
from odoo.exceptions import UserError


class ResUsers(models.Model):
    _inherit = "res.users"

    def _single_active_company_limit_active(self):
        """Tell whether the user must keep a single active company.

        Returns:
            bool: True when Single Active Company and Multi Companies both
            apply.
        """
        self.ensure_one()
        return self.has_group(
            "res_users_single_active_company.group_single_active_company"
        ) and self.has_group("base.group_multi_company")

    @api.model
    def apply_single_active_company(self, company_id):
        """Check that an allowed company may be the only active company.

        The browser stores the active company. This method does not write
        the user's default company or linked contacts.

        Args:
            company_id (int): Company the user wants to keep active.

        Returns:
            bool: True when the company is allowed.

        Raises:
            UserError: The limit is off, or the company is not allowed.
        """
        user = self.env.user
        if not user._single_active_company_limit_active():
            raise UserError(_("Single Active Company is not enabled for this user."))
        company = self.env["res.company"].browse(company_id)
        if company.exists() not in user.company_ids:
            raise UserError(_("Select an allowed company."))
        return True
