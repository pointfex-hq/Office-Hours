# Office Hours

Team Argon is building a private assistant for one instructor and one course. It drafts answers to Gmail and WhatsApp Business questions using approved course material. The instructor controls what may be sent and can pause either channel.

**Start here** · [MVP issues](https://github.com/pointfex-hq/Office-Hours/milestone/1) · [Work breakdown](docs/planning/WBS.md) · [Schedule](docs/planning/Gantt.md) · [Contribution guide](CONTRIBUTING.md)

## First handoffs

[Kickoff and intake](https://github.com/pointfex-hq/Office-Hours/issues/1) are complete. This branch contains planning documents and synthetic examples. The Django application and local setup instructions belong to [the backend foundation](https://github.com/pointfex-hq/Office-Hours/issues/9). No running service is implied.

| Lead | First work | Handoff |
| --- | --- | --- |
| Shahariar | [A3 · Delegation](https://github.com/pointfex-hq/Office-Hours/issues/2) | Record permitted scope privately. Share redacted decisions before A11–A13. Own Gmail normalization after A9, A13 and the Day 2 checkpoint. |
| Rahid | [A4–A6 · Foundation](https://github.com/pointfex-hq/Office-Hours/issues/9) | Verify access, document local setup and prove migrations, health and CI. Agree on the intake schema with Alvi and Hafizur. |
| Alvi | [A7/A9 · Gmail](https://github.com/pointfex-hq/Office-Hours/issues/13) and [A8/A10 · WhatsApp](https://github.com/pointfex-hq/Office-Hours/issues/14) | Track sandbox access and authorized channel evidence separately. Hand Gmail to Shahariar after Day 2. |
| Hafizur | [A11 · Course evidence](https://github.com/pointfex-hq/Office-Hours/issues/19) and [A13 · Fixtures](https://github.com/pointfex-hq/Office-Hours/issues/20) | After A3, prepare approved sources and agree on synthetic payloads with Rahid and Alvi. |
| Abed | [A13 · Review cards](https://github.com/pointfex-hq/Office-Hours/issues/20) | Use the agreed fixture states for both channels after Hafizur’s payload handoff. D2 needs D1. |

## Shared references

- [Requirements and acceptance tests](docs/requirements/SRS.md)
- [System flow](docs/architecture/system-architecture.md) and [proposed message contracts](docs/architecture/api-contracts.md)
- [Kickoff and demonstration plan](docs/management/kickoff.md), [service inventory](docs/management/service-inventory.md) and [project decisions](docs/management/project-decisions.md)

Use fictional examples for parallel design. Keep all live credentials, contact lists, private correspondence, instructor records and evaluation keys outside this public repository.
