# NEXUS Level 2 local workflow

Level 2 consumes a persisted Level 1 report. Its deterministic planner requires
a verified originating cause for a corrective recommendation. It withholds
changes for unresolved or incomplete investigations, marks false alarms as
requiring no corrective action, and uses monitoring guidance when a later
healthy observation is recorded but the initiating cause is unresolved.

Each proposal is checked against the report identity, evidence references,
target resources, contradictory findings, sensitive text, validation steps and
rollback considerations. Dependency-connected resources are reported as
potential exposure until evidence confirms impact. A missing prior healthy
state remains unknown; NEXUS does not invent a snapshot or restoration version.

Approval packages are local, immutable version snapshots tied to the report
digest. The SQLite store records decisions and review events atomically, with
stale-version and duplicate-decision checks. Reject and revision actions
require feedback. Revision comments cannot change the evidence or authorize an
operation. Approval only records a human decision. The application has no
remediation, deployment or rollback endpoint.

## Manual demonstration

1. Start NEXUS locally and open the workspace.
2. Choose **New investigation**, select **Shipment transformation**, and start
   the investigation in offline rules-based mode.
3. Open **Remediation and review**. Confirm the schema proposal, cited
   investigation evidence, risk, affected resources, validation and rollback
   sections.
4. Open **Approval package**, inspect the version and decision history, and
   export JSON or Markdown if desired.
5. Record a human decision. Approval displays: “Recommendation approved. No
   operational changes have been applied.” The **Workflow replay** tab shows
   the persisted Level 2 stages and ends with that human decision.

False alarms show “No corrective action required.” An inconclusive
investigation withholds approval and lists additional evidence needed.

## Verification and limits

Run the backend suite with `.venv\Scripts\pytest.exe -q`, Python checks with
`.venv\Scripts\ruff.exe check app` and `.venv\Scripts\ruff.exe format --check
app`, and frontend checks from `frontend` with `npm run typecheck`, `npm run
build`, `npm test`, and `npm run test:level2`.

Level 2 is deterministic and provider-independent. This implementation did not
call an external model or connect to a production platform. Local synthetic
journeys verify integration and review safety; they do not establish
production readiness or field accuracy.
