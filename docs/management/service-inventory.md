# Service inventory

Planned services for the pilot. Dates are coordination targets in December 2026. DevOps manages hosted resources and production secrets. Owners verify readiness with sandbox data and keep operational details private.

| Service | Contact | Target | Evidence requested |
| --- | --- | --- | --- |
| GitHub and Actions | Rahid | 19 Dec | Team access, dev PR checks and release branch mapping |
| Dokploy | Rahid / DevOps | Active | Single Django service, HTTPS, migration procedure and database-aware health check |
| Supabase PostgreSQL (requested; pending approval) | Rahid / DevOps | TBD | Free-tier/cost approval, SSL, isolated data, capacity and recovery contact |
| n8n Community | Alvi | 20 Dec | Host owner, persistent volume and restart check |
| ngrok | Alvi | 19 Dec | Restricted HTTPS routing and private editor |
| Gmail API and OAuth | Alvi then Shahariar | 19 Dec | Sandbox consent, registered redirect and controlled mailbox |
| WhatsApp Business Cloud | Alvi | 19 Dec | Sandbox webhook verification, message and status handling |
| Groq | Hafizur | 20 Dec | Model availability, data terms and account limits |
| Release coordination | Shahariar | 19 Dec | Confirm DevOps contact, escalation and rollback ownership |

Before adopting any service, update the implementation guide and environment template with names and safe placeholders only. Inform DevOps of routing and migration needs. Never publish callback values, account identifiers, actual limits tied to private accounts or keys here.
