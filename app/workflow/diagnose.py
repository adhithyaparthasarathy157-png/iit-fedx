"""Verify a narrow operational cause, or retain alternatives without asserting a cause."""

import re
from datetime import UTC, datetime
from itertools import islice
from typing import Literal
from uuid import UUID, uuid5

from pydantic import AwareDatetime, Field, model_validator

from app.adapters.models import (
    Cloud,
    Commit,
    Configuration,
    Edge,
    Log,
    Metric,
    Pipeline,
    Quality,
    Schema,
)
from app.assessment.engine import assess_snapshot
from app.assessment.log_failures import classify_log_failure, mentions_identifier
from app.assessment.models import Assessment
from app.evidence.models import EvidenceReference
from app.evidence.store import SQLiteStore
from app.hypotheses.models import ConfidenceAssessment
from app.hypotheses.plan import Candidate
from app.schemas.enums import ConfidenceLevel, FailureDomain, VerificationStatus
from app.schemas.signal import AbnormalSignal
from app.security.redaction import REDACTED
from app.workflow.controller import _digest, _history
from app.workflow.diagnosis import CausalClaim, RootCauseDiagnosis
from app.workflow.execution import Checkpoint
from app.workflow.reconstruction import (
    Event,
    Impact,
    Limits,
    dependencies,
    reconstruct,
    refs,
    same_execution,
)
from app.workflow.report import IncidentReport
from app.workflow.state import InvestigationState


class Diagnosis(RootCauseDiagnosis):
    prerequisite_event: UUID | None = None
    blocked_event: UUID | None = None
    diagnosis_id: UUID
    investigation_id: UUID
    signal_id: UUID
    created: AwareDatetime
    domain: FailureDomain
    resolution: Literal["supported", "competing", "inconclusive", "none"]
    contradictory: list[EvidenceReference]
    context: list[EvidenceReference]
    assumptions: list[str]
    alternative_hypotheses: list[Candidate]
    unknown_stages: list[str]
    decision_summaries: list[str]


class Report(IncidentReport):
    diagnosis: Diagnosis
    timeline: list[Event]
    impacts: list[Impact]
    assessment: Assessment
    execution: Checkpoint
    next_checks: list[str]
    human_review: bool
    limitations: list[str]
    traversal: Limits
    execution_duration_ms: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def consistent(self):
        d = self.diagnosis
        known = {r.evidence_id for r in self.evidence_references}
        cited = {r.evidence_id for r in d.context + d.contradictory}
        cited.update(
            r.evidence_id
            for claim in d.causal_claims
            for r in (*claim.supporting_evidence, *claim.contradictory_evidence)
        )
        cited.update(r.evidence_id for impact in self.impacts for r in impact.evidence)
        cited.update(k for f in self.assessment.findings for k in f.evidence_ids)
        cited.update(k for s in self.execution.steps for k in s.evidence)
        cited.update(
            key
            for event in self.execution.hypothesis_events
            for key in (
                *event.supporting_evidence_ids,
                *event.contradictory_evidence_ids,
                *event.contextual_evidence_ids,
            )
        )
        cited.update(k for h in d.alternative_hypotheses for k in h.contextual_ids)
        if (
            not cited <= known
            or self.investigation_id != d.investigation_id
            or self.execution.investigation_id != self.investigation_id
            or self.assessment.investigation_id != self.investigation_id
            or self.original_signal.signal_id != d.signal_id
            or self.assessment.signal_id != d.signal_id
            or (d.resolution == "supported")
            != (d.verification_status == VerificationStatus.VERIFIED)
            or (d.resolution == "supported")
            != any(
                claim.role == "originating_root_cause"
                and claim.verification_status == VerificationStatus.VERIFIED
                for claim in d.causal_claims
            )
            or (d.root_cause_description is not None) != (d.resolution == "supported")
            or not set(d.causal_chain)
            <= {
                claim.claim_id
                for claim in d.causal_claims
                if claim.verification_status == VerificationStatus.VERIFIED
            }
            or (d.prerequisite_event is not None and d.prerequisite_event not in known)
            or (d.blocked_event is not None and d.blocked_event not in known)
        ):
            raise ValueError("unsupported report")
        return self


def _claim(
    plan,
    kind,
    description,
    evidence,
    *,
    role,
    status,
    source=None,
    target=None,
    relationship=None,
    contradictory=(),
    uncertainty=None,
    domain=FailureDomain.UNKNOWN,
):
    ids = tuple(sorted(set(evidence), key=str))
    return CausalClaim(
        claim_id=uuid5(plan.investigation_id, f"claim/{kind}/" + "/".join(map(str, ids))),
        description=description,
        supporting_evidence=refs(ids),
        contradictory_evidence=refs(contradictory),
        verification_status=status,
        role=role,
        failure_domain=domain,
        source_resource=source,
        target_resource=target,
        relationship=relationship,
        uncertainty=uncertainty,
    )


def _compatible(*observations):
    keys = {}
    for row in observations:
        for key, value in row.correlations.items():
            if REDACTED in value or keys.setdefault(key, value) != value:
                return False
    return True


def _mentions(text, identifier):
    return bool(
        identifier
        and REDACTED not in identifier
        and re.search(rf"(?<![\w-]){re.escape(identifier)}(?![\w-])", text, re.I)
    )


def _qualified_schema_refs(text):
    """Return explicit dataset.table references with common SQL quoting forms."""
    identifier = r'(?:`([^`]+)`|"([^"]+)"|\[([^\]]+)\]|([\w-]+))'
    pair = re.compile(rf"(?<![\w-]){identifier}\s*\.\s*{identifier}(?![\w-])", re.I)
    refs = set()
    for match in pair.finditer(text):
        groups = match.groups()
        left = next(value for value in groups[:4] if value is not None)
        right = next(value for value in groups[4:] if value is not None)
        refs.add((left.casefold(), right.casefold()))
    return refs


def _schema_identity_is_unambiguous(message, schema, observations):
    """Require explicit qualified identity or a unique unqualified table identity."""
    identity = (schema.dataset.casefold(), schema.table.casefold())
    qualified = _qualified_schema_refs(message)
    if qualified:
        # Explicit different identity is contrary evidence, not a weak match.
        same_table = {item for item in qualified if item[1] == identity[1]}
        return identity in same_table and same_table == {identity}
    if not _mentions(message, schema.table):
        return False
    possible = {
        (row.dataset.casefold(), row.table.casefold())
        for row in observations
        if isinstance(row, Schema) and _mentions(message, row.table)
    }
    return possible == {identity}


def _origins(plan, rows, sources):
    """Look for a specific mechanism, preserving the independent observation IDs."""
    for key, log in rows.items():
        if (
            not isinstance(log, Log)
            or log.resource != plan.resource
            or key not in plan.assessment.references("support")
            or log.timestamp is None
        ):
            continue
        failure = classify_log_failure(log.message)
        if not failure or (log.severity or "").lower() not in {"error", "fatal", "critical"}:
            continue
        domain, _ = failure
        prior = [
            (k, r)
            for k, r in rows.items()
            if r.resource == log.resource
            and r.timestamp is not None
            and r.timestamp < log.timestamp
            and _compatible(r, log)
        ]
        if domain == FailureDomain.SCHEMA_CONTRACT:
            schema_observations = [row for _, row in prior if isinstance(row, Schema)]
            tables = {}
            for k, row in prior:
                if isinstance(row, Schema) and _schema_identity_is_unambiguous(
                    log.message, row, schema_observations
                ):
                    tables.setdefault((row.dataset, row.table), []).append((k, row))
            for (dataset, table), versions in tables.items():
                if len(versions) < 2:
                    continue
                versions.sort(key=lambda item: (item[1].timestamp, item[1].version, str(item[0])))
                if len({row.timestamp for _, row in versions}) != len(versions):
                    # Same-time snapshots cannot establish a unique temporal transition.
                    continue
                (old_id, old), (new_id, new) = versions[-2:]
                if (
                    old.timestamp >= new.timestamp
                    or old.version == new.version
                    or any(
                        row.timestamp in {old.timestamp, new.timestamp} for _, row in versions[:-2]
                    )
                    or not _compatible(old, new, log)
                ):
                    continue
                removed = {c.name.casefold() for c in old.columns} - {
                    c.name.casefold() for c in new.columns
                }
                for name in sorted(removed):
                    column = re.escape(name)
                    if REDACTED.casefold() not in name and re.search(
                        rf"\b(?:unknown column|no such column|unrecognized name)"
                        rf"[: ]+[\"'`]?{column}\b"
                        rf"|\bcolumn [\"'`]?{column}\b.{{0,12}}(?:missing|not found)",
                        log.message,
                        re.I,
                    ):
                        yield _claim(
                            plan,
                            "schema-change",
                            f"Column {name} was removed from {dataset}.{table} before the "
                            "consumer reported that column missing.",
                            (old_id, new_id, key),
                            role="originating_root_cause",
                            status=VerificationStatus.VERIFIED,
                            source=new.resource,
                            target=log.resource,
                            relationship="schema change -> transformation column failure",
                            domain=domain,
                        )
                new_columns = {column.name.casefold(): column for column in new.columns}
                for old_column in old.columns:
                    new_column = new_columns.get(old_column.name.casefold())
                    if (
                        new_column is None
                        or old_column.type.casefold() == new_column.type.casefold()
                        or not _mentions(log.message, old_column.name)
                        or not re.search(
                            rf"\bexpected\s+{re.escape(old_column.type)}\s+(?:for\s+)?"
                            rf"{re.escape(old_column.name)}\b.{{0,40}}"
                            rf"\b(?:got|found|received)\s+{re.escape(new_column.type)}\b",
                            log.message,
                            re.I,
                        )
                    ):
                        continue
                    yield _claim(
                        plan,
                        "schema-type-change",
                        f"Column {old_column.name} changed from {old_column.type} to "
                        f"{new_column.type} before the consumer rejected that type.",
                        (old_id, new_id, key),
                        role="originating_root_cause",
                        status=VerificationStatus.VERIFIED,
                        source=new.resource,
                        target=log.resource,
                        relationship="schema type change -> matching projection type failure",
                        domain=domain,
                    )
            if not tables and not _qualified_schema_refs(log.message):
                # A field-only error is attributable only when one retrieved
                # schema transition matches the field and the reported type pair.
                type_matches = []
                identities = {
                    (row.dataset, row.table) for _, row in prior if isinstance(row, Schema)
                }
                for dataset_name, table_name in identities:
                    versions = sorted(
                        (
                            (schema_id, schema)
                            for schema_id, schema in prior
                            if isinstance(schema, Schema)
                            and (schema.dataset, schema.table) == (dataset_name, table_name)
                        ),
                        key=lambda item: (item[1].timestamp, item[1].version, str(item[0])),
                    )
                    if len({schema.timestamp for _, schema in versions}) != len(versions):
                        continue
                    for (before_id, before), (after_id, after) in zip(
                        versions, versions[1:], strict=False
                    ):
                        if (
                            before.version == after.version
                            or before.timestamp is None
                            or after.timestamp is None
                            or before.timestamp >= after.timestamp
                            or not _compatible(before, after, log)
                        ):
                            continue
                        after_columns = {column.name.casefold(): column for column in after.columns}
                        for before_column in before.columns:
                            after_column = after_columns.get(before_column.name.casefold())
                            if (
                                after_column is None
                                or before_column.type.casefold() == after_column.type.casefold()
                                or not re.search(
                                    rf"\bexpected\s+{re.escape(before_column.type)}\s+(?:for\s+)?"
                                    rf"{re.escape(before_column.name)}\b.{{0,40}}"
                                    rf"\b(?:got|found|received)\s+{re.escape(after_column.type)}\b",
                                    log.message,
                                    re.I,
                                )
                            ):
                                continue
                            type_matches.append(
                                (before_id, after_id, before, after, before_column, after_column)
                            )
                if len(type_matches) == 1:
                    before_id, after_id, before, after, before_column, after_column = type_matches[
                        0
                    ]
                    yield _claim(
                        plan,
                        "schema-type-change",
                        f"The sole retrieved schema transition matching the consumer error changed "
                        f"{before_column.name} from {before_column.type} to {after_column.type} "
                        f"in {after.dataset}.{after.table}.",
                        (before_id, after_id, key),
                        role="originating_root_cause",
                        status=VerificationStatus.VERIFIED,
                        source=after.resource,
                        target=log.resource,
                        relationship="unique matching field type change -> projection type failure",
                        domain=domain,
                        uncertainty=(
                            "The error omitted dataset and table identity; exactly one retrieved "
                            "schema transition matches the reported field and type pair."
                        ),
                    )
        elif domain == FailureDomain.AUTHORIZATION and log.error_code == "403":
            identity = log.payload.get("identity")
            permission = log.payload.get("permission")
            if not all(
                isinstance(v, str) and v and REDACTED not in v for v in (identity, permission)
            ):
                continue
            policies = [
                (k, r)
                for k, r in prior
                if isinstance(r, Configuration)
                and r.environment == log.payload.get("environment")
                and r.settings.get("identity") == identity
                and r.settings.get("permission") == permission
            ]
            if len(policies) < 2:
                continue
            (old_id, old), (new_id, new) = policies[-2:]
            if (
                old.timestamp < new.timestamp
                and old.version != new.version
                and not any(r.timestamp == old.timestamp for _, r in policies[:-2])
                and _compatible(old, new, log)
                and new.version == log.payload.get("policy_version")
                and REDACTED not in new.version
                and old.settings.get("allowed") is True
                and new.settings.get("allowed") is False
                and new.changes.get("allowed") is False
            ):
                yield _claim(
                    plan,
                    "access-change",
                    (
                        f"Policy {new.version} revoked {permission} for {identity}."
                        " The denial names that policy."
                    ),
                    (old_id, new_id, key),
                    role="originating_root_cause",
                    status=VerificationStatus.VERIFIED,
                    source=new.resource,
                    target=log.resource,
                    domain=domain,
                    relationship="policy revocation -> matching access denial",
                )
        elif domain == FailureDomain.CONFIGURATION:
            configs = [(k, r) for k, r in prior if isinstance(r, Configuration)]
            if not configs:
                continue
            cid, config = configs[-1]
            if any(r.timestamp == config.timestamp for _, r in configs[:-1]):
                continue
            for setting, value in config.changes.items():
                if (
                    setting in config.settings
                    and config.settings[setting] == value
                    and value != REDACTED
                    and log.payload.get("environment") == config.environment
                    and log.payload.get("configuration_version") == config.version
                    and _mentions(log.message, setting)
                    and re.search(
                        rf"\b{re.escape(setting)}\s+configuration\s+(invalid|mismatch|rejected)\b",
                        log.message,
                        re.I,
                    )
                ):
                    yield _claim(
                        plan,
                        "configuration-change",
                        f"The changed setting {setting} was explicitly rejected.",
                        (cid, key),
                        role="originating_root_cause",
                        status=VerificationStatus.VERIFIED,
                        source=config.resource,
                        target=log.resource,
                        domain=domain,
                        relationship="effective configuration change -> explicit setting rejection",
                    )
        elif domain == FailureDomain.APPLICATION_CODE:
            for cid, commit in prior:
                if (
                    isinstance(commit, Commit)
                    and REDACTED not in commit.commit
                    and log.payload.get("regression_commit") == commit.commit
                    and log.payload.get("deployment") in commit.deployments
                    and log.payload.get("deployment") != REDACTED
                    and any(_mentions(log.message, path) for path in commit.files)
                ):
                    yield _claim(
                        plan,
                        "deployment",
                        "A regression record identifies the deployed revision and changed file.",
                        (cid, key),
                        role="originating_root_cause",
                        status=VerificationStatus.VERIFIED,
                        source=commit.resource,
                        target=log.resource,
                        domain=domain,
                        relationship="deployed revision -> recorded runtime regression",
                    )
        elif domain in {FailureDomain.API_DEPENDENCY, FailureDomain.CONNECTIVITY}:
            for eid, edge in rows.items():
                if (
                    not isinstance(edge, Edge)
                    or edge.target != log.resource
                    or edge.resource == edge.target
                    or edge.relationship not in {"data_flow", "runtime_dependency", "api_call"}
                ):
                    continue
                for cid, cloud in rows.items():
                    if (
                        not isinstance(cloud, Cloud)
                        or cloud.resource != edge.resource
                        or sources[cid] not in plan.policy.authoritative_health_sources
                        or cloud.kind.lower() not in {"health", "availability"}
                        or cloud.status.lower() not in {"down", "unavailable", "outage"}
                        or edge.timestamp is None
                        or cloud.timestamp is None
                        or not edge.timestamp <= cloud.timestamp < log.timestamp
                        or not _compatible(edge, cloud, log)
                        or not (
                            _mentions(log.message, cloud.service)
                            or _mentions(log.message, edge.resource)
                        )
                        or not re.search(
                            r"\b(unavailable|down|outage|connection refused)\b", log.message, re.I
                        )
                    ):
                        continue
                    states = [
                        (k, r)
                        for k, r in rows.items()
                        if isinstance(r, Cloud)
                        and (r.resource, r.service) == (cloud.resource, cloud.service)
                        and r.kind.lower() in {"health", "availability"}
                        and r.timestamp is not None
                        and cloud.timestamp <= r.timestamp < log.timestamp
                    ]
                    latest = max(states, key=lambda item: item[1].timestamp, default=None)
                    if (
                        latest is None
                        or latest[0] != cid
                        or latest[1].status.lower() not in {"down", "unavailable", "outage"}
                    ):
                        continue
                    yield _claim(
                        plan,
                        "dependency",
                        "An upstream outage preceded the dependent operation's availability error.",
                        (eid, cid, key),
                        role="originating_root_cause",
                        status=VerificationStatus.VERIFIED,
                        source=edge.resource,
                        target=edge.target,
                        domain=FailureDomain.CLOUD_SERVICE,
                        relationship="upstream service degradation -> downstream operation failure",
                    )


def _pipeline_cause(plan, rows):
    points = [(key, row) for key, row in rows.items() if isinstance(row, Pipeline)]
    pairs = {}
    for child_id, child in points:
        if child.status.casefold() != "upstream_failed":
            continue
        for parent_id, parent in points:
            if (
                parent.status.casefold() in {"failed", "failure", "timed_out"}
                and parent.task
                and child.task
                and child.task != parent.task
                and child.upstream == [parent.task]
                and same_execution(parent, child)
                and parent.timestamp
                and child.timestamp
                and parent.timestamp < child.timestamp
            ):
                # Only a later numbered attempt in the same run supersedes a failed retry.
                if parent.retry is not None and any(
                    other.task == parent.task
                    and same_execution(parent, other)
                    and other.retry is not None
                    and other.retry > parent.retry
                    and other.timestamp
                    and parent.timestamp < other.timestamp < child.timestamp
                    for _, other in points
                ):
                    continue
                pairs[(parent_id, child_id)] = (parent, child)
    if len(pairs) != 1:
        return None
    (parent_id, child_id), (parent, child) = next(iter(pairs.items()))
    recoveries = [
        key
        for key, recovery in points
        if recovery.status.casefold() in {"success", "succeeded"}
        and same_execution(parent, recovery)
        and recovery.task in {None, parent.task, child.task}
        and recovery.timestamp >= parent.timestamp
    ]
    return _claim(
        plan,
        "pipeline-prerequisite",
        "A failed prerequisite blocked its dependent task in the same execution.",
        (parent_id, child_id),
        role="proximate_failure",
        status=(
            VerificationStatus.CONTRADICTED
            if any(rows[key].timestamp <= child.timestamp for key in recoveries)
            else VerificationStatus.INCONCLUSIVE
            if recoveries
            else VerificationStatus.VERIFIED
        ),
        source=parent.resource,
        target=child.resource,
        relationship="failed task -> declared blocked prerequisite",
        uncertainty="The underlying reason for the prerequisite failure is not established.",
        domain=FailureDomain.DATA_PIPELINE,
        contradictory=recoveries,
    ), (parent_id, child_id)


def _later_same_execution_recovery(claim, observation, rows):
    """A later successful retry resolves an incident; it does not erase its cause."""
    if (
        not isinstance(observation, Log)
        or observation.timestamp is None
        or (observation.severity or "").casefold() in {"error", "fatal", "critical"}
        or not re.search(
            r"\b(?:recover(?:ed|y)|healthy|retry\s+(?:succeeded|completed)|"
            r"(?:completed|succeeded|successful)\s+(?:after\s+)?(?:retry|recovery))\b",
            observation.message,
            re.I,
        )
    ):
        return False
    if claim.target_resource and observation.resource != claim.target_resource:
        return False
    for reference in claim.supporting_evidence:
        failure = rows.get(reference.evidence_id)
        if (
            isinstance(failure, Log)
            and failure.timestamp is not None
            and failure.timestamp < observation.timestamp
            and failure.resource == observation.resource
            and classify_log_failure(failure.message)
            and (failure.severity or "").casefold() in {"error", "fatal", "critical"}
            and set(failure.correlations).intersection(observation.correlations)
            and _compatible(failure, observation)
        ):
            return True
    return False


def _evidence_causes(plan, rows, sources, impacts):
    local = {k: r for k, r in rows.items() if r.resource == plan.resource}
    # Two matches are sufficient to withhold promotion and avoid an unbounded join.
    roots = list(islice(_origins(plan, rows, sources), 2))
    against = set(plan.assessment.references("against"))
    if len(roots) > 1 or against or plan.assessment.incident_status != "confirmed":
        revised = []
        for claim in roots:
            if claim.verification_status != VerificationStatus.VERIFIED:
                revised.append(claim)
                continue
            relevant_against = against - {ref.evidence_id for ref in claim.supporting_evidence}
            if claim.role in {"originating_root_cause", "proximate_failure"}:
                relevant_against = {
                    key
                    for key in relevant_against
                    if not _later_same_execution_recovery(claim, rows.get(key), rows)
                }
            if claim.failure_domain == FailureDomain.CLOUD_SERVICE:
                support_cloud = [
                    rows[ref.evidence_id]
                    for ref in claim.supporting_evidence
                    if isinstance(rows.get(ref.evidence_id), Cloud)
                ]
                latest_supported = max(
                    support_cloud,
                    key=lambda item: item.timestamp,
                    default=None,
                )
                if latest_supported is not None:
                    relevant_against = {
                        key
                        for key in relevant_against
                        if not isinstance(rows.get(key), Cloud)
                        or rows[key].resource != latest_supported.resource
                        or rows[key].service != latest_supported.service
                        or rows[key].timestamp is None
                        or rows[key].timestamp >= latest_supported.timestamp
                    }
            revised.append(
                claim.model_copy(
                    update={
                        "verification_status": VerificationStatus.INCONCLUSIVE,
                        "contradictory_evidence": refs(relevant_against),
                        "uncertainty": "The evidence does not isolate one cause.",
                    }
                )
                if relevant_against or plan.assessment.incident_status != "confirmed"
                else claim
            )
        roots = revised
    claims = list(roots)
    root_log_ids = {
        ref.evidence_id
        for claim in roots
        if claim.role == "originating_root_cause"
        and claim.verification_status == VerificationStatus.VERIFIED
        and claim.failure_domain == FailureDomain.CLOUD_SERVICE
        for ref in claim.supporting_evidence
        if isinstance(rows.get(ref.evidence_id), Log)
    }
    pipeline = _pipeline_cause(plan, local)
    for key, row in local.items():
        if key not in plan.assessment.references("support"):
            continue
        ids = [key]
        role = "proximate_failure"
        if isinstance(row, Log) and (row.severity or "").lower() in {"error", "fatal", "critical"}:
            failure = classify_log_failure(row.message)
            if not failure:
                continue
            domain, label = failure
            if key in root_log_ids and domain == FailureDomain.API_DEPENDENCY:
                continue
            description = f"An explicit {label} was recorded for {row.resource}."
            relationship = "recorded operation failure"
            if pipeline:
                parent_id = pipeline[1][0]
                parent = local[parent_id]
                if (
                    row.timestamp < parent.timestamp
                    and _compatible(row, parent)
                    and any(
                        k in parent.correlations
                        for k in row.correlations
                        if k in {"execution_id", "job", "job_id", "task_execution_id"}
                    )
                ):
                    ids.append(parent_id)
                    relationship = "operation error -> same execution task failure"
                    description = f"The {label} preceded the same job's task failure."
        elif isinstance(row, Quality) and (row.outcome or "").lower() in {
            "failed",
            "fail",
            "invalid",
            "error",
        }:
            description = f"Data quality check '{row.check}' failed on {row.resource}."
            relationship = "failed quality expectation"
            domain = FailureDomain.DATA_QUALITY
        elif (
            isinstance(row, Cloud)
            and row.kind.lower() in {"health", "availability"}
            and sources[key] in plan.policy.authoritative_health_sources
            and row.status.lower() in {"down", "outage", "unavailable"}
        ):
            description = f"Service {row.service} was reported {row.status}."
            relationship = "reported service degradation"
            domain = FailureDomain.CLOUD_SERVICE
            matching_logs = []
            for log_id, log in rows.items():
                if not (
                    isinstance(log, Log)
                    and log.resource == plan.resource
                    and (log.severity or "").casefold() in {"error", "fatal", "critical"}
                    and log.timestamp is not None
                    and row.timestamp is not None
                    and row.timestamp < log.timestamp
                    and mentions_identifier(log.message, row.service)
                    and re.search(
                        r"\b(?:did not respond|failed to respond|unavailable|outage|down)\b",
                        log.message,
                        re.I,
                    )
                ):
                    continue
                latest = max(
                    (
                        (health_id, health)
                        for health_id, health in rows.items()
                        if isinstance(health, Cloud)
                        and health.resource == row.resource
                        and health.service == row.service
                        and health.kind.casefold() in {"health", "availability"}
                        and health.timestamp is not None
                        and health.timestamp < log.timestamp
                    ),
                    key=lambda item: item[1].timestamp,
                    default=None,
                )
                if latest is not None and latest[0] == key:
                    matching_logs.append((log_id, log))
            ids.extend(log_id for log_id, _ in matching_logs)
            if matching_logs:
                description = (
                    f"Service {row.service} was reported {row.status}, and the later "
                    "consumer log records that this service did not respond."
                )
                relationship = "service outage -> matching consumer request failure"
        elif isinstance(row, Metric):
            rule = next(
                (m for m in plan.policy.metrics if (m.metric, m.unit) == (row.metric, row.unit)),
                None,
            )
            if (
                not rule
                or row.value <= rule.upper
                or key not in plan.assessment.references("support")
            ):
                continue
            description = f"Metric {row.metric} exceeded its configured upper limit."
            relationship = "observed metric breach"
            domain = rule.domain
            role = "contributing_condition"
        else:
            continue
        matching_log_times = [
            local[log_id].timestamp
            for log_id in ids
            if log_id in local and isinstance(local[log_id], Log)
        ]
        disputed = [
            k
            for k in against
            if k in local
            and k not in ids
            and type(local[k]) is type(row)
            and local[k].timestamp >= row.timestamp
            and _compatible(row, local[k])
            and not (
                isinstance(row, Cloud)
                and isinstance(local[k], Cloud)
                and row.service == local[k].service
                and local[k].status.casefold() in {"healthy", "available", "up"}
                and any(stamp < local[k].timestamp for stamp in matching_log_times)
            )
        ]
        claims.append(
            _claim(
                plan,
                domain.value,
                description,
                ids,
                role=role,
                status=VerificationStatus.INCONCLUSIVE
                if disputed or key in against
                else VerificationStatus.VERIFIED,
                contradictory=disputed,
                source=row.resource,
                target=row.resource,
                relationship=relationship,
                domain=domain,
            )
        )
    if pipeline:
        claims.append(pipeline[0])
    for impact in impacts:
        if impact.status == "observed_propagation":
            evidence = [r.evidence_id for r in impact.evidence]
            edge = next(
                rows[k]
                for k in evidence
                if isinstance(rows[k], Edge) and rows[k].target == impact.resource
            )
            claims.append(
                _claim(
                    plan,
                    "propagation",
                    "A downstream task was blocked in the same run.",
                    evidence,
                    role="downstream_symptom",
                    status=VerificationStatus.VERIFIED,
                    source=edge.resource,
                    target=edge.target,
                    relationship="upstream failure -> blocked resource",
                    domain=FailureDomain.DATA_PIPELINE,
                )
            )
    return claims, pipeline[1] if pipeline else (None, None)


def _links(plan, rows, sources, impacts):
    """Create provisional candidate claims, then promote only structured evidence patterns."""
    claims = [
        _claim(
            plan,
            f"candidate-{candidate.hypothesis_id}",
            candidate.description,
            candidate.supporting_evidence_ids,
            role="alternative_explanation",
            status=(
                VerificationStatus.CONTRADICTED
                if candidate.contradictory_evidence_ids and candidate.status == "rejected"
                else VerificationStatus.INCONCLUSIVE
                if candidate.contradictory_evidence_ids
                else VerificationStatus.UNVERIFIED
            ),
            source=candidate.originating_resource,
            target=candidate.affected_resource,
            relationship="provisional hypothesis",
            domain=candidate.proposed_failure_domain,
            contradictory=candidate.contradictory_evidence_ids,
            uncertainty="Candidate evidence does not independently verify this explanation.",
        )
        for candidate in plan.candidates
        if candidate.supporting_evidence_ids
    ]
    verified, pair = _evidence_causes(plan, rows, sources, impacts)
    claims.extend(verified)
    unique = {claim.claim_id: claim for claim in claims}
    return list(unique.values()), pair


def diagnose(
    store: SQLiteStore, investigation_id: UUID, signal: AbnormalSignal, limits: Limits | None = None
) -> Report:
    cp = store.checkpoint(investigation_id)
    if (
        not cp
        or cp.outcome == "running"
        or cp.pending
        or cp.signal_digest != _digest(signal.model_dump(mode="json"))
    ):
        raise ValueError("terminal verified investigation required")
    p = store.get_plan(investigation_id, cp.plan_id)
    calls = store.history(investigation_id, limit=257)
    if (
        not p
        or cp.plan_digest != _digest(p.model_dump(mode="json"))
        or _history(calls) != cp.history_digest
        or len(calls) != cp.call_count
    ):
        raise ValueError("snapshot mismatch")
    keys = {r.evidence_id for c in calls for r in c.retrieved_evidence}
    state = InvestigationState(
        investigation_id=investigation_id,
        original_signal=signal,
        budget=cp.budget,
        usage=cp.usage,
        tool_calls=calls,
        evidence_references=refs(keys),
        missing_evidence=["Incomplete"] if cp.incomplete else [],
    )
    a, points = assess_snapshot(state, store, p.policy)
    if a != p.assessment:
        raise ValueError("assessment mismatch")
    limits = Limits.model_validate(limits.model_dump()) if limits else Limits()
    timeline, rows, gaps = reconstruct(state, store, p, points)
    if cp.outcome == "interrupted" or cp.reason in {
        "budget_exhausted",
        "deadline_exceeded",
        "model_budget_exhausted",
    }:
        gaps.add("Execution stopped before investigation could finish.")
    nodes, edges, impacts = dependencies(p, rows, limits, gaps)
    sources = {event.event_id: event.source for event in timeline if event.clock == "event"}
    rows = dict(
        sorted(
            rows.items(),
            key=lambda item: (item[1].timestamp, type(item[1]).__name__, item[1].model_dump_json()),
        )
    )
    claims, (parent, child) = _links(p, rows, sources, impacts)
    verified_claims = [
        claim for claim in claims if claim.verification_status == VerificationStatus.VERIFIED
    ]
    root_claim = next(
        (claim for claim in verified_claims if claim.role == "originating_root_cause"), None
    )
    proximate_claim = next(
        (
            claim
            for claim in verified_claims
            if claim.role == "proximate_failure"
            and (
                not root_claim
                or any(r in root_claim.supporting_evidence for r in claim.supporting_evidence)
            )
        ),
        None,
    )
    # A list of simultaneous failures is not a causal sequence. Only extend
    # a chain where the next verified claim shares an observed event.
    chain = []
    linked = set()
    for claim in verified_claims:
        ids = {ref.evidence_id for ref in claim.supporting_evidence}
        if claim.role != "contributing_condition" and (not chain or linked & ids):
            chain.append(claim.claim_id)
            linked.update(ids)
    root_verified = root_claim is not None
    resolution = (
        "supported"
        if root_verified
        else "competing"
        if len([item for item in p.candidates if item.supporting_evidence_ids]) > 1
        or sum(claim.role == "originating_root_cause" for claim in claims) > 1
        else "inconclusive"
        if claims
        else "none"
    )
    if not root_verified and verified_claims:
        gaps.add("Underlying initiating cause for the observed failure remains unknown.")
    if not verified_claims and a.incident_status != "false_alarm":
        gaps.add("No causal relationship passed application verification.")
    gap_list = sorted(gaps)
    did = uuid5(investigation_id, str(cp.plan_id))
    supporting_ids = {
        reference.evidence_id
        for claim in verified_claims
        for reference in claim.supporting_evidence
    }
    source_types = {type(rows[k]) for k in supporting_ids}
    contradictions = set(a.references("against")) | {
        ref.evidence_id for claim in claims for ref in claim.contradictory_evidence
    }
    alternative_count = len([item for item in p.candidates if item.supporting_evidence_ids])
    if root_verified:
        level = (
            "high"
            if len(root_claim.supporting_evidence) >= 3
            and len(source_types) >= 2
            and not contradictions
            and alternative_count <= 1
            and not gaps
            else "medium"
            if len(supporting_ids) >= 2 and not contradictions
            else "low"
        )
    elif verified_claims:
        linked_pair = any(len(c.supporting_evidence) >= 2 for c in verified_claims)
        level = "medium" if linked_pair and not contradictions else "low"
    else:
        level = "insufficient"
    root_confidence = ConfidenceAssessment(
        level=(
            ConfidenceLevel.MEDIUM
            if root_claim and len(root_claim.supporting_evidence) >= 3
            else ConfidenceLevel.LOW
            if root_claim
            else ConfidenceLevel.INSUFFICIENT
        ),
        rationale=(
            "A unique initiating mechanism is supported by cited evidence."
            if root_claim
            else "No originating cause passed verification."
        ),
        uncertainty=(
            root_claim.uncertainty or "Confidence is ordinal, not a calibrated probability."
            if root_claim
            else "Additional source or execution correlation is needed."
        ),
    )
    d = Diagnosis(
        prerequisite_event=parent,
        blocked_event=child,
        diagnosis_id=did,
        investigation_id=investigation_id,
        signal_id=signal.signal_id,
        created=datetime.now(UTC),
        domain=(
            root_claim.failure_domain
            if root_claim
            else proximate_claim.failure_domain
            if proximate_claim
            else next(
                (h.proposed_failure_domain for h in p.candidates if h.supporting_evidence_ids),
                FailureDomain.UNKNOWN,
            )
        ),
        root_cause_description=root_claim.description if root_claim else None,
        proximate_cause=proximate_claim.description if proximate_claim else None,
        originating_resource=root_claim.source_resource if root_claim else None,
        contributing_conditions=[
            claim.description for claim in verified_claims if claim.role == "contributing_condition"
        ],
        unresolved_cause=None
        if root_claim or a.incident_status == "false_alarm"
        else "The initiating cause is not established by retrieved evidence.",
        resolution=resolution,
        verification_status="verified" if root_verified else "inconclusive",
        causal_claims=claims,
        causal_chain=chain,
        affected_resources=[x.resource for x in impacts if x.status != "potential"],
        supporting_evidence=refs(supporting_ids | set(a.references("support"))),
        contradictory=refs(contradictions),
        context=refs(a.references("context")),
        alternative_hypotheses=p.candidates,
        assumptions=["Scheduler prerequisite identifiers are local to a run."]
        if parent and child
        else sorted({v for h in p.candidates for v in h.assumptions}),
        unknown_stages=(
            [] if root_claim or a.incident_status == "false_alarm" else ["initiating defect"]
        ),
        decision_summaries=[
            a.rationale,
            *(
                f"{step.tool} on {step.resource} returned {len(step.evidence)} records."
                for step in cp.steps
            ),
            *(event.summary for event in cp.reasoning_events if event.status == "succeeded"),
            f"Controller stopped with {cp.reason}. Diagnosis is {resolution}.",
        ],
        missing_evidence=gap_list,
        confidence=ConfidenceAssessment(
            level=level,
            rationale=(
                f"{len(supporting_ids)} supporting observations across {len(source_types)} "
                f"source types, {len(contradictions)} counterobservations, "
                f"{alternative_count} supported candidates and {len(gaps)} gaps. "
                + (
                    "An originating mechanism was verified."
                    if root_verified
                    else "Only a proximate condition was verified."
                    if verified_claims
                    else "No initiating mechanism was verified."
                )
            ),
            uncertainty="Ordinal assessment only; no calibrated probability is claimed.",
        ),
        root_cause_confidence=root_confidence,
    )
    reason = {
        "false_alarm": "completed",
        "budget_exhausted": "budget_exhausted",
        "deadline_exceeded": "budget_exhausted",
        "model_budget_exhausted": "budget_exhausted",
        "authorization_rejected": "security_policy_rejected",
        "human_input": "manual_stop",
    }.get(cp.reason, "tool_failure" if cp.outcome == "interrupted" else "insufficient_evidence")
    if root_verified and cp.reason in {"no_eligible_actions", "low_value"}:
        reason = "completed"
    if cp.outcome == "interrupted":
        completion_status = "interrupted"
    elif cp.incomplete or reason in {
        "budget_exhausted",
        "security_policy_rejected",
        "tool_failure",
        "manual_stop",
    }:
        completion_status = "partial"
    else:
        completion_status = "complete"
    return Report(
        incident_id=uuid5(did, "report"),
        investigation_id=investigation_id,
        original_signal=signal,
        incident_status=a.incident_status,
        severity=a.severity,
        failure_domains=a.state_update()["failure_domains"],
        diagnosis=d,
        assessment=a,
        timeline=timeline,
        impacts=impacts,
        dependency_nodes=nodes,
        dependency_edges=edges,
        evidence_references=refs(keys),
        missing_evidence=gap_list,
        execution=cp,
        traversal=limits,
        investigation_summary=f"{a.incident_status} on {p.resource}. {a.rationale}",
        usage_summary=cp.usage,
        termination_reason=reason,
        completion_status=completion_status,
        human_review=a.incident_status != "false_alarm",
        next_checks=sorted(
            set(a.recommended_collection)
            | {x.expected_evidence for x in p.actions}
            | ({"Inspect the failed prerequisite run."} if parent and child else set())
        ),
        limitations=[
            "Source clock precision and observation independence are unknown.",
            "Temporal proximity alone does not establish causation.",
        ],
        execution_duration_ms=sum(call.execution_duration_ms for call in calls),
    )


def verify_report(store: SQLiteStore, signal: AbnormalSignal, report: Report):
    """Validate submissions by replay. A schema alone cannot establish factual truth."""
    expected = diagnose(store, report.investigation_id, signal, report.traversal)
    if report != expected.model_copy(
        update={
            "execution_duration_ms": report.execution_duration_ms,
            "diagnosis": expected.diagnosis.model_copy(
                update={"created": report.diagnosis.created}
            ),
        }
    ):
        raise ValueError("unsupported incident report")
