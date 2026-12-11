# Recent Transactions

Cashy reads an account's recent activity (`adw_cashy_recent_transactions.py --json-out`); this takes the **debits**
through Mazda's own statement store (`rol_finances/tools/receipt_scanning_tools/store_statement_transactions.py`),
as if the statement had just been scanned, then publishes the "Recent Transactions" page.

`adw_interface_recent_transactions.py` is the ADW: one observable phase per step (request, read, shape, route, store,
record, publish). `build_application()` is its only composition root; every step here sits behind an `I`-prefixed Protocol in
`interfaces.py`.

| Step | Rule |
|---|---|
| shape | posted debits with a date and amount only; credits, pending rows and rows whose direction the page did not state are listed as skipped, with the reason |
| route | last four in `Known_Credit_Cards_and_Banks.xlsx` -> **ORG 1** (ROL Finance); unknown, or listed in `account_orgs.json` (EG's own) -> **ORG 3**, whose books are their own since 2026-12-11: database `eg_adams_finance` and `vendor_category_eg_taxes.yaml`, chosen by rol_finances' `e_two_e_processing/org_books.json` (nonprofit_finance refuses org_id 3) |
| store | Mazda's tool does the duplicate check, vendor resolution and insert; uncategorized rows wait for review. **Dry run unless `--apply`.** Runs over SSH on the machine holding the books (`--store-host`). Mazda keeps the read in a folder of its own, `scanned_statements/<year>/<stem>/<stem>.json`, and Cashy's sign-in picture (passed as `--companion-file`) beside it as `<stem>.jpg` |
| record | with `--apply` only: the stored expense ids are added to `recently_stored.json` in the ADW Generated folder. The dashboard's **Recently Stored** tab (`/recently_stored.html`) shows those expenses in the same Verified Transactions table and category picker as Recent Report, so a person checks and marks each one verified |
| publish | writes `recent_transactions.html` into the dashboard's ADW Generated folder; the Reports tab "Recent Transactions" iframes it |

The workbook does not say whose each account is. Put any last four that is EG's own in `account_orgs.json`
(`{"1234": 3}`), which beats the workbook.

Tests (offline): `cd adws && uv run --with pydantic --with pytest pytest -q recent_transactions/tests`.
Run data (the read, the evidence copy) lands in the gitignored `adw_data/recent_transactions/`.
