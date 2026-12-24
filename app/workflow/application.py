"""Reusable composition of the existing read-only Level 1 investigation path."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from time import perf_counter
from uuid import UUID

from app.adapters.catalog import Catalog
from app.assessment.engine import assess
from app.assessment.models import Policy
from app.config import Settings
from app.evidence.store import SQLiteStore
from app.hypotheses.planner import plan
from app.providers.base import LLMProvider
from app.schemas.signal import AbnormalSignal
from app.tools.gateway import Gateway
from app.tools.registry import Registry
from app.workflow.controller import investigate
from app.workflow.diagnose import Report, diagnose, verify_report
from app.workflow.discovery import discover_initial
from app.workflow.execution import Limits
from app.workflow.state import InvestigationState


@dataclass(frozen=True)
class InvestigationConfiguration:
    settings: Settings
    store: SQLiteStore
    registry: Registry
    authorized_resources: frozenset[str]
    policy: Policy | None = None
    provider: LLMProvider | None = None
    initial_reads: int = 5


def investigate_incident(
    signal: AbnormalSignal,
    configuration: InvestigationConfiguration,
    limits: Limits | None = None,
) -> Report:
    """Run discovery, assessment, adaptive investigation, diagnosis and replay verification."""
    started = perf_counter()
    limits = Limits.model_validate(limits.model_dump()) if limits else Limits()
    signal = AbnormalSignal.model_validate(signal.model_dump())
    if signal.resource_id not in configuration.authorized_resources:
        raise ValueError("signal resource is outside the configured authorization scope")
    state = InvestigationState(
        original_signal=signal,
        budget=configuration.settings.investigation_budget,
    )
    gateway = Gateway(
        state,
        configuration.registry,
        configuration.store,
        configuration.authorized_resources,
        configuration.settings,
    )
    policy = configuration.policy or Policy(as_of=signal.timestamp + timedelta(minutes=3))
    gateway._constrain(limits.seconds, limits.total_calls)
    with gateway._control():
        discover_initial(
            state,
            configuration.store,
            gateway,
            policy,
            max_reads=configuration.initial_reads,
            max_records=limits.records,
        )
    initial = plan(
        state,
        configuration.store,
        gateway,
        policy,
        assess(state, configuration.store, policy),
    )
    checkpoint = investigate(
        state,
        configuration.store,
        gateway,
        initial,
        limits=limits,
        provider=configuration.provider,
    )
    report = diagnose(configuration.store, checkpoint.investigation_id, signal)
    verify_report(configuration.store, signal, report)
    report.execution_duration_ms = round((perf_counter() - started) * 1000)
    return report


class LocalInvestigationApplication:
    """Local single-process API composition around a trusted source catalog."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def investigate(self, signal: AbnormalSignal) -> Report:
        catalog_root = self.settings.source_catalog_path.resolve(strict=True)
        catalog = Catalog.load(catalog_root)
        store = SQLiteStore(self.settings.database_path)
        registry = Registry()
        catalog.register(registry, catalog_root, store.path)
        resources = frozenset(
            resource for source in catalog.sources for resource in source.resources
        )
        cloud_sources = tuple(
            source.source for source in catalog.sources if source.category == "cloud"
        )
        policy = Policy(
            as_of=signal.timestamp + timedelta(minutes=3),
            authoritative_health_sources=cloud_sources,
        )
        report = investigate_incident(
            signal,
            InvestigationConfiguration(
                settings=self.settings,
                store=store,
                registry=registry,
                authorized_resources=resources,
                policy=policy,
            ),
        )
        store.save_report(report)
        return report

    def investigate_isolated(
        self, signal: AbnormalSignal, registry: Registry, resources: frozenset[str]
    ) -> Report:
        """Run against only the trusted readers registered for this request."""
        if not resources:
            raise ValueError("isolated source scope is empty")
        store = SQLiteStore(self.settings.database_path)
        scope = resources | {signal.resource_id}
        cloud_sources = tuple(
            name
            for name, (definition, _) in registry.snapshot().items()
            if definition.operation == "cloud"
        )
        report = investigate_incident(
            signal,
            InvestigationConfiguration(
                settings=self.settings,
                store=store,
                registry=registry,
                authorized_resources=frozenset(scope),
                policy=Policy(
                    as_of=signal.timestamp + timedelta(minutes=3),
                    authoritative_health_sources=cloud_sources,
                ),
                initial_reads=10,
            ),
        )
        store.save_report(report)
        return report

    def get(self, investigation_id: UUID) -> Report | None:
        return SQLiteStore(self.settings.database_path).get_report(investigation_id)

    def evidence(self, investigation_id: UUID, *, limit: int, offset: int):
        report = self.get(investigation_id)
        if report is None:
            return None
        store = SQLiteStore(self.settings.database_path)
        return store.list_evidence(report.investigation_id, limit=limit, offset=offset)
