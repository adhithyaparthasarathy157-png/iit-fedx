# NEXUS incident report

Created: 24 Dec 2026, 01:39 PM UTC

## Signal

- **Source:** Logistics Monitor
- **Resource:** Billing ETL
- **Reported at:** 01 Apr 2026, 01:00 PM UTC
- **Alert:** Billing export stopped publishing invoices

## Assessment

- **Outcome:** Confirmed incident
- **Severity:** Medium
- **Failure areas:** Authorization
- **Summary:** The evidence verified the root cause: Policy iam-42 revoked invoices.write for invoice-writer. The denial names that policy.

## Diagnosis

- **Root cause:** Policy IAM 42 revoked invoices.write for Invoice Writer. The denial names that policy.
- **Immediate cause:** An explicit authorization failure was recorded for Billing ETL.
- **Originating resource:** Billing ETL
- **Affected resources:** Billing ETL
- **Root cause confidence:** Medium. 3 observations from 2 source categories support this assessment. No contradictory evidence was found. 1 evidence gap remains. An originating mechanism was verified.
- **Confidence note:** Confidence reflects the strength of available evidence.

## Causal claims and evidence

- Alternative Explanation — Unverified: An access rule may have blocked the service identity.
- Supporting evidence: Evidence 05 — Log Analysis · Billing ETL
- Originating Root Cause — Verified: Policy IAM 42 revoked invoices.write for Invoice Writer. The denial names that policy.
- Supporting evidence: Evidence 03 — Configuration Record · Billing ETL; Evidence 05 — Log Analysis · Billing ETL; Evidence 04 — Configuration Record · Billing ETL
- Proximate Failure — Verified: An explicit authorization failure was recorded for Billing ETL.
- Supporting evidence: Evidence 05 — Log Analysis · Billing ETL

## Evidence gaps

- Observation gap between 2026-04-01T12:52:00+00:00 and 2026-04-01T12:58:00+00:00.

## Investigation timeline

- 01 Apr 2026, 12:50 PM UTC — Dependencies for Service Identity. Context only. No operational effect established. (Event time; Observed). Evidence: Evidence 01 — Dependency Analysis · Billing ETL; Evidence 02 — Dependency Analysis · Service Identity
- 01 Apr 2026, 12:52 PM UTC — Configuration for Billing ETL. Context only. No operational effect established. (Event time; Observed). Evidence: Evidence 03 — Configuration Record · Billing ETL
- 01 Apr 2026, 12:58 PM UTC — Configuration for Billing ETL. Context only. No operational effect established. (Event time; Observed). Evidence: Evidence 04 — Configuration Record · Billing ETL
- 01 Apr 2026, 12:59 PM UTC — Logs for Billing ETL. Explicit authorization failure / Recorded error (Event time; Observed). Evidence: Evidence 05 — Log Analysis · Billing ETL
- 01 Apr 2026, 01:00 PM UTC — Signal for Billing ETL. Reported anomaly (Signal time; Observed). Evidence: None linked
- 24 Dec 2026, 01:39 PM UTC — Read for Billing ETL. logs succeeded (Action time; Observed). Evidence: Evidence 05 — Log Analysis · Billing ETL
- 24 Dec 2026, 01:39 PM UTC — Read for Billing ETL. dependencies succeeded (Action time; Observed). Evidence: Evidence 01 — Dependency Analysis · Billing ETL
- 24 Dec 2026, 01:39 PM UTC — Read for Billing ETL. configuration succeeded (Action time; Observed). Evidence: Evidence 03 — Configuration Record · Billing ETL; Evidence 04 — Configuration Record · Billing ETL
- 24 Dec 2026, 01:39 PM UTC — Read for Service Identity. dependencies succeeded (Action time; Observed). Evidence: Evidence 02 — Dependency Analysis · Service Identity

## Investigation activity

- Direct operational evidence supports an incident even if recovery followed.
- Retrieved 1 record using Dependency Analysis for Service Identity.
- The investigation ended because further investigation was unlikely to add useful evidence. Diagnosis status: supported.
- Log Analysis for Billing ETL — Completed in 0 ms.  Evidence: Evidence 05 — Log Analysis · Billing ETL
- Dependency Analysis for Billing ETL — Completed in 0 ms.  Evidence: Evidence 01 — Dependency Analysis · Billing ETL
- Configuration Review for Billing ETL — Completed in 0 ms.  Evidence: Evidence 03 — Configuration Record · Billing ETL; Evidence 04 — Configuration Record · Billing ETL
- Dependency Analysis for Service Identity — Completed in 0 ms.  Evidence: Evidence 02 — Dependency Analysis · Service Identity
- The investigation stopped because: Further investigation was unlikely to add useful evidence.

## Execution and usage

- **Mode:** Rules-Based Analysis
- **Duration:** 146 ms
- **Tool calls:** 4
- **Model requests:** 0
- **Tokens:** 0 reported and 0 estimated
