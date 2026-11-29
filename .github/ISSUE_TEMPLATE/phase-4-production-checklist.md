---
name: Phase 4 production checklist
about: Track production readiness using the repository's main-only branch workflow
title: "Phase 4 production readiness: "
labels: [production-readiness]
assignees: []
---

## Goal

Complete and verify the Portal-OS Phase 4 production-readiness work tracked by this issue.

## Workflow

- [ ] Use `main` as the only long-lived/integration branch; do not introduce `develop`, `staging`, or release branches.
- [ ] Keep staging and production as deployment environments, not Git branches.
- [ ] Land changes to `main` following the repository's required review and branch-protection rules; do not bypass protections.
- [ ] Confirm the relevant checks pass on `main` before promoting a deployment.

## Scope and acceptance criteria

_Write the concrete outcome, constraints, and acceptance criteria for this issue._

- [ ] Acceptance criterion 1:
- [ ] Acceptance criterion 2:

## Production checklist

### Pre-launch

- [ ] Confirm the latest `main` build and deployment to the staging environment succeeded.
- [ ] Back up production data and verify the restore procedure.
- [ ] Exercise critical user workflows and record results.
- [ ] Brief the on-call team and confirm incident and rollback procedures.
- [ ] Confirm monitoring, alerts, and deployment communications are ready.

### Go-live

- [ ] Confirm the approved `main` commit SHA being deployed.
- [ ] Deploy using the approved production environment and monitor health, errors, and latency.
- [ ] Run smoke tests and verify login, core workflows, and email notifications.
- [ ] Confirm database and dependent services are healthy.
- [ ] Record deployment outcome and any follow-up issues.

### Post-launch

- [ ] Monitor service stability, logs, and alerts for the agreed observation period.
- [ ] Confirm backups and alert routing are working.
- [ ] Record user feedback and incidents; create follow-up issues where needed.
- [ ] Complete the post-launch review and document any operational changes.

## Exact files changed

_List every changed, added, or deleted repository-relative path. Do not use directory-only summaries._

- [ ] `path/to/file` — change and reason:

## Exact tests and verification

- [ ] Backend tests pass: `docker compose exec backend pytest` (from `Portal-OS-main/`, with the stack running).
- [ ] Frontend tests pass: `cd Portal-OS-main/viewport && npm install && npm test -- --run`
- [ ] Frontend production build passes: `cd Portal-OS-main/viewport && npm run build`
- [ ] `git diff --check` passes.
- [ ] Review `git status --short` and `git diff --name-status`; confirm every changed path is listed above and no unrelated files or secrets are included.
- [ ] Record exact commands, outcomes, and any skipped checks below.

### Existing test files relevant to verification

- Backend: `Portal-OS-main/core-engine/tests/test_audit.py`
- Backend: `Portal-OS-main/core-engine/tests/test_config.py`
- Backend: `Portal-OS-main/core-engine/tests/test_health.py`
- Backend: `Portal-OS-main/core-engine/tests/test_migrations.py`
- Backend: `Portal-OS-main/core-engine/tests/test_readiness.py`
- Frontend: `Portal-OS-main/viewport/__tests__/App.test.jsx`

## Verification results

- Commit SHA on `main`:
- Commands run and pass/fail results:
- Deployment environment and result:
- Skipped checks and reason:

## Risks, dependencies, and follow-ups

- Risks or blockers:
- Dependencies:
- Follow-up issue links:
