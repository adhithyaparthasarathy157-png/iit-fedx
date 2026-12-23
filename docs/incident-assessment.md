# Task 04 incident assessment

Run `uv --cache-dir .uv-cache --offline run --locked python -m app.demo_assessment`
after setup. The demo uses the Task 03 shipment catalog and a temporary
latency export. Each scenario has its own investigation. It prints actual
evidence IDs, observed and potential effects, uncertainty and rationale.

## Calling the detector

```python
from app.assessment.engine import assess
from app.assessment.models import MetricRule, Policy

policy = Policy(
    as_of="2026-05-04T08:06:00Z",
    metrics=[MetricRule(metric="latency", unit="ms", upper=300)],
    authoritative_health_sources=["service_probe"],
)
result = assess(state, store, policy)
updated = type(state).model_validate(state.model_dump() | result.state_update())
```

Use a trusted gateway-owned InvestigationState after all calls finish.
The example bound illustrates configuration. There is no default latency
limit or trusted health source. Keep policy outside source records and model
control. Assessment checks the full persisted call sequence and reference
set, then resolves each ID within the investigation. Tool, version, resource,
type, origin and content integrity must agree. Invalid ownership, altered
history or corrupted content raises a validation error. Stop and investigate
the mismatch. A result deserialized elsewhere is not proof of ownership.

The detector never fetches from adapters or charges a new tool or model
call. Limits are 256 distinct facts, 256 audit entries and 4096 occurrence
references per snapshot. Larger collections are rejected. The gateway owns
collection deadlines. Local repository reads and validation add time after
collection. Do not run concurrent writers against the assessment snapshot.

## Evidence and time

Only validated diagnostic JSON from the authorized gateway is interpreted.
Source text is never treated as instructions. Reports use fixed descriptions
and trusted IDs. Findings group evidence as support, against or context
relative to the incident signal. A later recovery can counter continuing
impact while leaving an earlier incident established.

An aware as_of cutoff controls event time during replay. It must be at or
after the signal. The signal and observations must be within window_seconds
(default 900) of the cutoff, including endpoints. Undated and future events,
other resources and differing shared correlation values are excluded.
Acquisition time is separate. For prospective evaluation the caller must
also restrict the snapshot to information actually available at the cutoff.

## Decision rules

- A recorded pipeline failure or timed-out execution supports disruption.
  Match retries by pipeline, DAG, run and task. A later success preserves
  the earlier failure. Success before failure or in a different run is
  background context. Pending or delayed work alone indicates possible delay.
- A recorded failed quality check supports local degradation. Mismatches
  without verdicts and numeric thresholds with explicit metadata.bound of
  upper or lower are supporting indicators only. No default bound is inferred.
- Authoritative cloud availability or health readings can establish an
  outage alone. Untrusted-source outage readings flag possible exposure.
  Other cloud events, history, repository changes and configuration snapshots
  are context. Changed schema columns indicate possible incompatibility.
- Errors grouped by code and correlation within max_gap_seconds (120)
  indicate concentration. Structured payload.recovered records recovery.
  Warnings, errors and historical diagnoses alone never confirm an incident.
- Metrics use exact names, units and label sets. One timestamp counts once.
  Three consecutive distinct samples above a configured upper bound spanning
  at least min_span_seconds (60) with no gap above 120 seconds establish
  sustained degradation. Opposite readings at the same time force uncertainty.
- A likely false alarm requires counterevidence. For every metric named by
  observed_metrics, a continuous series starting by signal time must end
  with two in-range observations at or after the signal separated by at
  least half the minimum span, with at most one breach. Alternatively a
  trusted healthy reading must match source_metadata.availability_service
  at or after signal time. Unresolved errors, missing coverage, partial calls,
  unavailable sources or conflicts prevent dismissal. Duplicate retrieval
  or a stale alert alone gives no assurance of health.
- An explicit availability service selects the service check. Other
  service health readings are excluded. Simultaneous opposing outcomes
  leave that group disputed. Independent confirmed disruption takes precedence over
  later recovery. All remaining ambiguous cases are inconclusive.

## Severity and confidence

Use the highest observed impact. Local quality failure is low. Pipeline
failure and sustained metric degradation are medium. Unrecovered failed
attempts with distinct retry numbers and times, or an authoritative outage,
are high. Continuous outage observations spanning critical_outage_seconds
(600) without intervening success are critical. Other outcomes have unknown
severity. No loss, SLA breach, user count or downstream outage is inferred.

Confidence is ordinal. Separate impact types from separate sources without
shared correlation or coverage gaps can raise confidence to high. Otherwise
confirmed and likely false alarms receive medium and inconclusive receives
low. Source diversity is a heuristic. Missing correlation does not prove
statistical independence.

Without a bound, five or more continuous pre-signal samples permit a
descriptive range comparison only. Zero variance needs no division.
Outliers can widen the range. No imputation, model fitting, calibrated
probability or significance claim is made. The synthetic scenarios do not
measure generalization. Masking can impair parsing or remove correlation.
Unparseable observations add a gap. Only reviewed offline exports should
be used. Hashes do not authenticate sources.

## Future integration

Audit 02 adds Assessment.domains. Recorded pipeline, failed quality and
trusted availability outcomes suggest data_pipeline, data_quality and
cloud_service respectively. Sustained metrics can use MetricRule.domain
when explicitly configured. An empty list means no supported category.
Context or a schema revision alone cannot establish a cause. DomainAssessment
contains support and opposing IDs, a rationale and low confidence for gaps
or disputes, otherwise medium. state_update includes distinct domain values.
Episode references are checked against assessment findings. Serialized output
still needs ownership verification before reuse. No hypothesis is generated.
See the [plan](requirements-traceability.md) for Tasks 05–08.
