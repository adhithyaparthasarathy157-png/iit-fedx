# NEXUS incident report

Created: 24 Dec 2026, 01:38 PM UTC

## Signal

- **Source:** Logistics Monitor
- **Resource:** Shipment Transformation
- **Reported at:** 01 Apr 2026, 11:00 AM UTC
- **Alert:** Shipment transformation exceeds its failure threshold

## Assessment

- **Outcome:** Confirmed incident
- **Severity:** Medium
- **Failure areas:** Schema compatibility
- **Summary:** The evidence verified the root cause: Column zone was removed from landing.shipments before the consumer reported that column missing.

## Diagnosis

- **Root cause:** Column zone was removed from landing.shipments before the consumer reported that column missing.
- **Immediate cause:** An explicit schema contract failure was recorded for Shipment Transformation.
- **Originating resource:** Shipment Transformation
- **Affected resources:** Shipment Transformation
- **Root cause confidence:** Medium. 3 observations from 2 source categories support this assessment. No contradictory evidence was found. 3 evidence gaps remain. An originating mechanism was verified.
- **Confidence note:** Confidence reflects the strength of available evidence.

## Causal claims and evidence

- Alternative Explanation — Unverified: A changed column contract may have broken a consumer.
- Supporting evidence: Evidence 08 — Log Analysis · Shipment Transformation
- Originating Root Cause — Verified: Column zone was removed from landing.shipments before the consumer reported that column missing.
- Supporting evidence: Evidence 08 — Log Analysis · Shipment Transformation; Evidence 06 — Schema Inspection · Shipment Transformation; Evidence 07 — Schema Inspection · Shipment Transformation
- Proximate Failure — Verified: An explicit schema contract failure was recorded for Shipment Transformation.
- Supporting evidence: Evidence 08 — Log Analysis · Shipment Transformation

## Evidence gaps

- Downstream propagation requires direct confirmation.
- Observation gap between 2026-04-01T10:50:00+00:00 and 2026-04-01T10:55:00+00:00.
- Observation gap between 2026-04-01T10:55:00+00:00 and 2026-04-01T10:58:00+00:00.

## Investigation timeline

- 01 Apr 2026, 10:50 AM UTC — Dependencies for Shipment Transformation. Retrieved dependencies observation (Event time; Context only). Evidence: Evidence 01 — Dependency Analysis · Delivery Dashboard; Evidence 03 — Dependency Analysis · Shipment Transformation
- 01 Apr 2026, 10:50 AM UTC — Dependencies for Raw Shipments. Context only. No operational effect established. (Event time; Observed). Evidence: Evidence 02 — Dependency Analysis · Shipment Transformation; Evidence 04 — Dependency Analysis · Raw Shipments
- 01 Apr 2026, 10:55 AM UTC — Logs for Shipment Transformation. Retrieved logs observation (Event time; Context only). Evidence: Evidence 05 — Log Analysis · Shipment Transformation
- 01 Apr 2026, 10:58 AM UTC — Schema inspection for Shipment Transformation. Column definitions changed (Event time; Observed). Evidence: Evidence 06 — Schema Inspection · Shipment Transformation
- 01 Apr 2026, 10:59 AM UTC — Schema inspection for Shipment Transformation. Column definitions changed (Event time; Observed). Evidence: Evidence 07 — Schema Inspection · Shipment Transformation
- 01 Apr 2026, 11:00 AM UTC — Logs for Shipment Transformation. Explicit schema contract failure / Recorded error (Event time; Observed). Evidence: Evidence 08 — Log Analysis · Shipment Transformation
- 01 Apr 2026, 11:00 AM UTC — Signal for Shipment Transformation. Reported anomaly (Signal time; Observed). Evidence: None linked
- 24 Dec 2026, 01:38 PM UTC — Read for Shipment Transformation. logs succeeded (Action time; Observed). Evidence: Evidence 05 — Log Analysis · Shipment Transformation; Evidence 08 — Log Analysis · Shipment Transformation
- 24 Dec 2026, 01:38 PM UTC — Read for Shipment Transformation. schema succeeded (Action time; Observed). Evidence: Evidence 06 — Schema Inspection · Shipment Transformation; Evidence 07 — Schema Inspection · Shipment Transformation
- 24 Dec 2026, 01:38 PM UTC — Read for Shipment Transformation. dependencies succeeded (Action time; Observed). Evidence: Evidence 02 — Dependency Analysis · Shipment Transformation; Evidence 03 — Dependency Analysis · Shipment Transformation
- 24 Dec 2026, 01:38 PM UTC — Read for Delivery Dashboard. dependencies succeeded (Action time; Observed). Evidence: Evidence 01 — Dependency Analysis · Delivery Dashboard
- 24 Dec 2026, 01:38 PM UTC — Read for Raw Shipments. dependencies succeeded (Action time; Observed). Evidence: Evidence 04 — Dependency Analysis · Raw Shipments

## Investigation activity

- Direct operational evidence supports an incident even if recovery followed.
- Retrieved 1 record using Dependency Analysis for Delivery Dashboard.
- Retrieved 1 record using Dependency Analysis for Raw Shipments.
- The investigation ended because further investigation was unlikely to add useful evidence. Diagnosis status: supported.
- Log Analysis for Shipment Transformation — Completed in 0 ms.  Evidence: Evidence 05 — Log Analysis · Shipment Transformation; Evidence 08 — Log Analysis · Shipment Transformation
- Schema Inspection for Shipment Transformation — Completed in 16 ms.  Evidence: Evidence 06 — Schema Inspection · Shipment Transformation; Evidence 07 — Schema Inspection · Shipment Transformation
- Dependency Analysis for Shipment Transformation — Completed in 0 ms.  Evidence: Evidence 02 — Dependency Analysis · Shipment Transformation; Evidence 03 — Dependency Analysis · Shipment Transformation
- Dependency Analysis for Delivery Dashboard — Completed in 0 ms.  Evidence: Evidence 01 — Dependency Analysis · Delivery Dashboard
- Dependency Analysis for Raw Shipments — Completed in 0 ms.  Evidence: Evidence 04 — Dependency Analysis · Raw Shipments
- The investigation stopped because: Further investigation was unlikely to add useful evidence.

## Execution and usage

- **Mode:** Rules-Based Analysis
- **Duration:** 220 ms
- **Tool calls:** 5
- **Model requests:** 0
- **Tokens:** 0 reported and 0 estimated
