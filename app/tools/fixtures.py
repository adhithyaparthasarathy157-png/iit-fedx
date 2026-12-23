from collections.abc import Mapping

from app.tools.registry import OPERATIONS, Batch, Definition, Observation, ReadParams, Registry


def register_fixture(
    registry: Registry, operation: str, resources: Mapping[str, list[Observation]]
) -> None:
    rows = {
        key: tuple(item.model_copy(deep=True) for item in values)
        for key, values in resources.items()
    }
    spec = Definition(
        tool_name="fixture_" + operation,
        description="In-memory " + operation,
        operation=operation,
        version="v1",
        capabilities={OPERATIONS[operation][0]},
        timeout=2,
        allowed_resource_patterns=tuple(rows),
    )

    def read(resource: str, params: ReadParams) -> bytes:
        items = rows[resource]
        return (
            Batch(records=items[: params.limit], truncated=len(items) > params.limit)
            .model_dump_json()
            .encode()
        )

    registry.register(spec, read)
