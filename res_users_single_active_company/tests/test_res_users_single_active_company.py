# Copyright 2026 XXP LLC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command

from odoo.addons.base.tests.common import BaseCommon

from .common import SingleActiveCompanyCommon


class TestResUsersSingleActiveCompany(SingleActiveCompanyCommon, BaseCommon):
    def test_group_implies_multi_company(self):
        """The group sits with Multi Companies and implies that group."""
        user = self._create_user(
            "sac_implied",
            [self.company_a, self.company_b],
            single_active_company=True,
            groups=self.group_user,
        )
        self.assertTrue(
            user.has_group(
                "res_users_single_active_company.group_single_active_company"
            ),
            "The user must belong to Single Active Company.",
        )
        self.assertTrue(
            user.has_group("base.group_multi_company"),
            "Single Active Company must imply Multi Companies.",
        )

    def test_limit_requires_multi_company_group(self):
        """Single Active Company does nothing without Multi Companies."""
        self.group_multi_company.write({"users": [Command.unlink(self.user.id)]})
        self.assertTrue(
            self.user.has_group(
                "res_users_single_active_company.group_single_active_company"
            ),
            "Single Active Company must stay assigned.",
        )
        self.assertFalse(
            self.user.has_group("base.group_multi_company"),
            "Multi Companies must be removed.",
        )
        self.assertFalse(
            self.user._single_active_company_limit_active(),
            "The limit must be off without Multi Companies.",
        )

    def test_group_keeps_allowed_companies(self):
        """Membership does not shrink the allowed company list."""
        self.assertTrue(
            self.user.has_group(
                "res_users_single_active_company.group_single_active_company"
            ),
            "The user must belong to Single Active Company.",
        )
        self.assertEqual(
            set(self.user.company_ids.ids),
            {self.company_a.id, self.company_b.id},
            "Allowed companies must stay unchanged.",
        )
