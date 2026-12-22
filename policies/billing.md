# Billing errors
Synthetic exercise only. Each row is a separate passage.

| ID | Search terms | Required evidence | Queue | Guidance |
|---|---|---|---|---|
| B1 | duplicate charged twice double repeated debit | status=posted peer=posted | billing | Send two matching posted debits to billing for duplicate investigation. |
| B2 | duplicate charged twice double repeated debit | status=posted peer=pending | monitor | Monitor a posted debit with a matching pending hold until the hold settles or expires. |
| B3 | duplicate charged twice double repeated debit | status=posted peer=none | human | A duplicate report without a matching debit needs manual reconciliation. |
| B4 | wrong amount overcharged price incorrect total | status=posted receipt=differs | billing | Send a posted amount that differs from the recorded receipt to billing for reconciliation. |
| B5 | wrong amount overcharged price incorrect total | status=posted receipt=matches | human | If the receipt agrees with the disputed posted amount, request manual review of the expected price. |
