This module allows to create counterpart transfers between companies
defined in multi-company configuration.

For each company, an **Intercompany Picking Creation Mode** and the
respective operation types can be configured. Based on this, when a
picking from company A to company B is processed, a new counterpart
picking in company B is created using the operation type defined in the
settings of that company.

The available creation modes are:

- **Reception Only** — create a reception in this company when a
  delivery is validated in another company.
- **Delivery Only** — create a delivery in this company for a reception
  awaited from it in another company. The counterpart is created on demand
  via the *Create Counterpart* button on the picking, or automatically
  via the *Create Delivery Counterpart Pickings* scheduled action.
  With *Sync Done Quantities*, when the delivery is done with a
  backorder, the reception is split the same way: it keeps the delivered
  quantities, and its backorder, holding the rest, becomes the origin of
  the delivery backorder.
  When the reception is done with a backorder, the delivery still open
  is split the same way: it keeps the received quantities, and its
  backorder, holding the rest, gets the reception backorder as origin.
  An open delivery backorder not linked yet (*Sync Done Quantities*
  unchecked) gets the reception backorder as origin, whatever its
  quantities.
- **Create Both** — create both a reception and a delivery depending on
  the direction of the validated transfer.
- **(empty)** — do not create any counterpart picking for this company
  (default).

Once a counterpart picking has been created, the origin picking is
locked to prevent modifications. Cancelling the origin picking also
cancels its counterpart(s).

Additional options (per destination company):

- **Sync Done Quantities** — copy the done quantities from the origin
  picking move lines to the counterpart move lines upon counterpart
  creation (*Reception*). With *Delivery*, the quantities done on the
  counterpart delivery are copied back to the awaited reception.
- **Share Lots / Serial Numbers** — make lots and serial numbers used on
  the origin picking company-independent (`company_id` set to empty) so
  they are reusable in the destination company without any duplication
  of traceability records. Such a lot is visible in **every** company,
  not only in the two concerned. When another company already has a lot
  with the same name and product, the lot of the destination company is
  used (created if needed) and the origin lot is not shared.

**Caution:**

Returns are not synchronized: returning an origin picking or a
counterpart creates no return in the other company.

Package (colisage) synchronisation across companies is not handled by
this module. Moving packages between companies was using destructive
operations on the source side in the original
stock_intercompany_bidirectional and it has not been ported.
