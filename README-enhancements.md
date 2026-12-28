## Implemented enhancements — deployment and live verification pending

The source update adds:

- A separate account-wide monthly AWS Budget template with actual-spend and forecast notifications.
- A short-lived operator-approved, principal-specific maintenance window that preserves alerts while pausing selected S3 mutations.
- Distinct restoration and publication timestamps, quantitative test targets, and an acceptance-report tool.
- Guarded recovery that restores secure bucket flags and removes only the labeled SSH test rule.
- The deployment permission, recorder-startup, dependency, and collector corrections discovered during the original lab.

See [the enhancement guide](docs/enhancements.md) and [operator permissions](docs/operator-permissions.md). Offline tests verify the local logic; live AWS behavior and email receipt still require evidence. Budget notifications are delayed and do not cap spending. The optional default $25 monthly threshold covers the account and is independent of the ten-week estimate.

Copy this section into the existing project README without replacing its current Author, LinkedIn, or screenshot sections.

Update any older README sentences that describe these source changes as merely proposed: the code is implemented and offline-tested, while AWS deployment, live validation, and observed email delivery remain pending.
