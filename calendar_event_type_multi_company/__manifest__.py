# Copyright 2019 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

{
    "name": "Calendar Event Type Multi Company",
    "summary": "Add multi-company management to calendar event type",
    "version": "20.0.1.0.0",
    "license": "AGPL-3",
    "author": "ACSONE SA/NV,Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/multi-company",
    "depends": ["calendar"],
    "data": [
        "security/ir.access.csv",
        "views/calendar_event_type.xml",
    ],
}
