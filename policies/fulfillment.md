# Orders and credits
Synthetic exercise only. Each row is a separate passage.

| ID | Search terms | Required evidence | Queue | Guidance |
|---|---|---|---|---|
| F1 | delivery missing parcel package received arrived order | status=posted shipping=overdue | orders | Investigate a missing shipment once its promised delivery date has passed. |
| F2 | delivery missing parcel package received arrived order | status=posted shipping=in_transit | monitor | Track a shipment still within its promised delivery window. |
| F3 | delivery missing parcel package received arrived order | status=posted shipping=delivered | human | Escalate a missing parcel with a delivered scan for manual proof-of-delivery review. |
| F4 | refund credit returned money reversal | status=posted refund_days>=7 | credits | Trace a promised refund that remains outstanding for seven or more calendar days. |
| F5 | refund credit returned money reversal | status=posted refund_days<7 | monitor | Monitor an outstanding refund for the first seven calendar days after confirmation. |
