This module displays, on each purchase order line, the stock available
at the supplier when that supplier is another company of the group
(intercompany purchases), so the buying company sees it as early as the
RFQ stage.

The displayed quantity is the **sum** of the stock of the supplier
company's warehouses flagged *Display stock on Sale Order Line*,
restricted to their *Sale Order Line Stock Locations* when set. It uses
the same warehouse settings and the same global stock field setting as
`sale_stock_qty_by_warehouse`.

When there is no stock, it shows the supplier's first expected
replenishment date for the product in the flagged warehouses, whatever
their *Sale Order Line Stock Locations*.
