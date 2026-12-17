# Copyright (C) 2026 - Today: GRAP (http://www.grap.coop)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


@openupgrade.migrate()
def migrate(env, version):
    _logger.info("Fix partner phone previously set as company dependant field.")
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE res_partner rp
            SET phone = tmp.new_phone
            FROM (
                SELECT
                    substring(res_id from 13)::int partner_id,
                    value_text new_phone
                FROM ir_property
                WHERE name = 'phone'
                AND res_id ilike 'res.partner,%'
                AND value_text != ''
            ) as tmp
        WHERE tmp.partner_id = rp.id
        AND rp.phone != tmp.new_phone;
        """,
    )
