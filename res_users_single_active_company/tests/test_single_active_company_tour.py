# Copyright 2026 XXP LLC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from uuid import uuid4

from odoo import Command
from odoo.tests.common import HttpCase

from .common import SingleActiveCompanyCommon


class TestSingleActiveCompanyTour(SingleActiveCompanyCommon, HttpCase):
    def _get_session_info(self, user):
        """Return session_info for a user through the HTTP session endpoint.

        Args:
            user (res.users): User to authenticate.

        Returns:
            dict: The ``result`` payload of ``/web/session/get_session_info``.
        """
        self.authenticate(user.login, user.login)
        payload = json.dumps({"jsonrpc": "2.0", "method": "call", "id": str(uuid4())})
        response = self.url_open(
            "/web/session/get_session_info",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(
            response.status_code,
            200,
            "The session info endpoint must answer OK.",
        )
        return response.json()["result"]

    def test_single_active_company_tour(self):
        """Test the single active company tour."""
        url = "/web#cids=%s,%s" % (self.company_a.id, self.company_b.id)
        self.start_tour(
            url,
            "res_users_single_active_company.single_active_company",
            login=self.user.login,
        )

    def test_session_info_flag_true(self):
        """session_info is set when the user has the group."""
        info = self._get_session_info(self.user)
        self.assertTrue(
            info["allow_single_company"],
            "The flag must be on for a user with the group.",
        )

    def test_session_info_flag_false(self):
        """session_info is unset when the user does not have the group."""
        info = self._get_session_info(self.user_plain)
        self.assertFalse(
            info["allow_single_company"],
            "The flag must be off without the group.",
        )

    def test_session_info_flag_false_without_multi_company(self):
        """The flag stays off when Multi Companies is removed."""
        self.group_multi_company.write({"users": [Command.unlink(self.user.id)]})
        info = self._get_session_info(self.user)
        self.assertFalse(
            info["allow_single_company"],
            "The flag must be off without Multi Companies.",
        )
