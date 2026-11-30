# Copyright 2026 XXP LLC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import UserError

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

    def test_apply_allowed_company_keeps_allowed_companies(self):
        """Applying an allowed company keeps the allowed companies."""
        user = self.user.with_user(self.user)
        allowed_ids = set(user.company_ids.ids)
        self.assertTrue(
            user.apply_single_active_company(self.company_b.id),
            "An allowed company must pass validation.",
        )
        self.assertEqual(
            user.company_id,
            self.company_a,
            "The saved default company must stay unchanged.",
        )
        self.assertEqual(
            set(user.company_ids.ids),
            allowed_ids,
            "Allowed companies must stay unchanged.",
        )

    def test_public_method_accepts_company_id(self):
        """The public method accepts a company id."""
        user = self.user.with_user(self.user)
        self.assertTrue(
            user.apply_single_active_company(self.company_a.id),
            "A company id must be accepted.",
        )
        self.assertEqual(
            user.company_id,
            self.company_a,
            "The saved default company must stay unchanged.",
        )
        self.assertEqual(
            set(user.company_ids.ids),
            {self.company_a.id, self.company_b.id},
            "Allowed companies must stay unchanged.",
        )

    def test_apply_company_outside_allowed_raises(self):
        """A company outside the allowed list raises an error."""
        other_company = self.env["res.company"].create({"name": "SAC Company C"})
        user = self.user.with_user(self.user)
        with self.assertRaises(UserError) as error:
            user.apply_single_active_company(other_company.id)
        self.assertEqual(
            error.exception.args[0],
            "Select an allowed company.",
            "A company outside the allowed list must be rejected.",
        )

    def test_apply_keeps_default_and_contacts(self):
        """Confirming another company does not move the user or contacts."""
        partner = self.user.partner_id
        partner.company_id = self.company_a
        child = self.env["res.partner"].create(
            {
                "name": "SAC Delivery",
                "parent_id": partner.id,
                "type": "delivery",
                "company_id": self.company_a.id,
            }
        )
        user = self.user.with_user(self.user)
        self.assertTrue(
            user.apply_single_active_company(self.company_b.id),
            "A non-default allowed company must pass validation.",
        )
        self.assertEqual(
            user.company_id,
            self.company_a,
            "The saved default company must stay unchanged.",
        )
        self.assertEqual(
            partner.company_id,
            self.company_a,
            "The linked contact must stay on the default company.",
        )
        self.assertEqual(
            child.company_id,
            self.company_a,
            "The child contact must stay on the default company.",
        )

    def test_apply_without_group_raises(self):
        """Applying a company without the group raises an error."""
        user = self.user_plain.with_user(self.user_plain)
        with self.assertRaises(UserError) as error:
            user.apply_single_active_company(self.company_a.id)
        self.assertEqual(
            error.exception.args[0],
            "Single Active Company is not enabled for this user.",
            "The limit must reject a user without the group.",
        )
