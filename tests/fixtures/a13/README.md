# A13 integration fixtures

These fictional Gmail and WhatsApp examples support the A13 review-card and intake handoff for issue #20. The `intake`, `review`, and `receipts` entries use the proposed fields in the [team's draft message contracts](https://github.com/pointfex-hq/Office-Hours/blob/f45d7ab5d5e2c44fc9e9ca0dc5e2529b30116be7/docs/architecture/api-contracts.md). The case names and evidence map are fixture metadata.

| Case | Before approval | Simulated receipt history after approval |
| --- | --- | --- |
| `gmail_format` | Show a draft supported by the current format rule. | Queued, accepted, then delivered after a delivery receipt. |
| `whatsapp_format` | Show a shorter draft supported by the same rule. | Queued, then unknown. Keep the same reservation and wait for reconciliation. |
| `whatsapp_extension` | Hold for a human decision. | No send attempt. |
| `gmail_format_and_extension` | Hold the whole message, including the routine question. | No send attempt. |
| `whatsapp_failed` | Show a draft awaiting review. | Queued, then failed following a simulated provider failure. |

Each receipt history shows snapshots of one reservation for the exact revision in the review item. Every review item starts with `not_sent`. The matching sender ID on both channels is intentional. Channel and account identify separate conversations and records.

Run the fixture checks from the checkout root with the Python standard library.

```powershell
python -B -m unittest discover -s tests -p test_a13_fixtures.py -v
```

These checks cover fixture content and references. Application authorization, provider delivery, and access isolation require separate integration tests. This is a workstation draft. A13 still needs the A3 and A11 handoffs, Rahid and Alvi's contract review, Abed's mock review cards, and Shahariar's verification.
