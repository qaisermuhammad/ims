from pathlib import Path

import yaml

from apps.contracts.operation_validators import OPERATION_VALIDATORS

OPENAPI_PATH = Path(__file__).resolve().parents[3] / "contracts" / "openapi" / "openapi.yaml"


def test_openapi_operations_match_the_api_validation_registry() -> None:
    document = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))

    def resolve_parameter(parameter: dict[str, object]) -> dict[str, object]:
        reference = parameter.get("$ref")
        if isinstance(reference, str):
            _, root, section, name = reference.split("/")
            return document[root][section][name]
        return parameter

    operations = {
        operation["operationId"]: operation
        for path_item in document["paths"].values()
        for method, operation in path_item.items()
        if method in {"get", "post", "put", "patch", "delete"}
    }

    assert set(operations) == set(OPERATION_VALIDATORS)
    assert len(operations) == 46

    for operation_id, operation in operations.items():
        expected_parts = set()
        if "requestBody" in operation:
            expected_parts.add("body")
        for raw_parameter in operation.get("parameters", []):
            parameter = resolve_parameter(raw_parameter)
            parameter_location = parameter["in"]
            if parameter_location in {"query", "path"}:
                expected_parts.add(parameter_location)
        assert expected_parts == set(OPERATION_VALIDATORS[operation_id]), operation_id
