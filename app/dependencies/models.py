"""Dependency relationships use explicit upstream-to-downstream direction."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.evidence.models import EvidenceReference
from app.hypotheses.models import ConfidenceAssessment
from app.schemas.base import StrictModel
from app.schemas.enums import DependencyRelationship
from app.schemas.signal import PrimitiveMetadata


class DependencyNode(StrictModel):
    node_id: UUID = Field(default_factory=uuid4)
    resource_name: str = Field(min_length=1, max_length=512)
    resource_type: str = Field(min_length=1, max_length=128)
    metadata: dict[str, PrimitiveMetadata] = Field(default_factory=dict)


class DependencyEdge(StrictModel):
    """An edge points from an upstream provider to its downstream dependent."""

    source_node_id: UUID
    target_node_id: UUID
    relationship_type: DependencyRelationship
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    relationship_confidence: ConfidenceAssessment

    @model_validator(mode="after")
    def require_distinct_nodes(self) -> DependencyEdge:
        if self.source_node_id == self.target_node_id:
            raise ValueError("dependency edges must connect distinct nodes")
        return self
