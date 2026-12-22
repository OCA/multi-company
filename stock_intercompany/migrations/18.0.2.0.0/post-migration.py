# Copyright 2026 Akretion
# @author Guillaume MASSON <guillaume.masson@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate(use_env=True)
def migrate(env, version):
    # intercompany_picking_creation_mode is new and defaults to empty
    # (synchronization inactive). Every company received a counterpart
    # reception before, with or without an intercompany reception type:
    # keep that behavior by switching them all to "in".
    env["res.company"].search([]).intercompany_picking_creation_mode = "in"
