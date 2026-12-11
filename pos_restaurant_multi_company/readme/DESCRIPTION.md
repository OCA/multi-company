This module adds support for multi company on Point of Sale restaurant
module.

- It adds `company_id` on `restaurant.floor` model (by default, the
  current company) and a related field on `restaurant.table` model. If
  defined, the floor will be accessible only in the given company.
- The Points of Sale of a floor must belong to the floor's company (standard
  Odoo company check).
- A multi-company access rule is applied on floors and tables: the user
  only sees those without company or of one of their allowed companies.

Printers (`pos.printer`) already have a `company_id` in Odoo core.
