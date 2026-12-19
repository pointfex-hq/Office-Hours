# Draft message contracts · A13 discussion

These synthetic examples let the UI, channels and backend discuss the same states. Field names are proposals for A13. No route, authentication scheme or schema is implemented by this PR. Hafizur prepares fixtures, Rahid and Alvi agree the interface, and Abed checks the visible states. Shahariar checks the Gmail mapping.

## Intake · B2, B3 and B6

```json
[
  {
    "channel": "gmail", "account_id": "demo-mail", "conversation_id": "thread-7",
    "provider_message_id": "mail-42", "sender_id": "student-1",
    "recipient_ids": ["demo-mail"], "received_at": "2026-12-21T04:00:00Z",
    "text": "What file type should I submit?", "flags": []
  },
  {
    "channel": "whatsapp", "account_id": "demo-chat", "conversation_id": "chat-7",
    "provider_message_id": "chat-42", "sender_id": "student-1",
    "recipient_ids": ["demo-chat"], "received_at": "2026-12-21T04:01:00Z",
    "text": "Can I submit late?", "flags": []
  }
]
```

IDs are fictional opaque references. Never merge contacts by sender alone. Scope duplicates to channel, account and provider message ID. A replay returns the same internal inbound ID without a second draft. Reject failed authentication before persistence. A provider status callback updates a receipt and never starts a conversation.

## Portal fixtures · D4 and E9

```json
[
  {
    "provider_message_id": "mail-42", "inbound_id": "in-1",
    "recipient_id": "student-1", "revision": 1, "evidence_ids": ["format-v2"],
    "draft": "Please submit a PDF.", "decision": "review",
    "reason": "review_mode", "delivery": "not_sent"
  },
  {
    "provider_message_id": "chat-42", "inbound_id": "in-2",
    "recipient_id": "student-1", "revision": 1, "evidence_ids": [],
    "draft": null, "decision": "review",
    "reason": "extension_request", "delivery": "not_sent"
  }
]
```

For this example only, format-v2 says PDF. An extension needs a human decision. Resolve the recipient from trusted inbound state. A stale revision requires fresh review. A saved draft never grants permission to send.

## Receipt · E7, E10 and E15

```json
{"reservation_id":"demo-claim-1","inbound_id":"in-1","revision":1,"delivery":"unknown","outbound_id":null}
```

| State | Expected behavior |
| --- | --- |
| not_sent | No submission. Explain the hold or await review. |
| queued | One reservation exists. Recheck eligibility before dispatch. |
| accepted | Provider accepted the request. Do not infer delivery. |
| delivered | Show only with supporting provider evidence. |
| failed | Record the failure and eligibility for controlled retry. |
| unknown | Freeze retries until reconciled. |

For review, agree how attachments, mismatched Reply-To, pause, stale evidence, duplicate events and the exact 24-hour boundary are represented. Test them without sending messages.
