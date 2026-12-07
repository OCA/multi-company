# Copyright 2026 XXP LLC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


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
