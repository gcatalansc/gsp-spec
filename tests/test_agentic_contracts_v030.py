from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest
import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROOT = ROOT / "core" / "gsp" / "schemas"
FIXTURE_ROOT = ROOT / "core" / "gsp" / "fixtures" / "conformance"

CONTRACTS = {
    "agentic.action.program": (
        "agentic.action.program.schema.json",
        "agentic-action-program-v2",
    ),
    "deterministic.agentic.route": (
        "deterministic.agentic.route.schema.json",
        "deterministic-agentic-route-v2",
    ),
    "agentic.action.proposal": (
        "agentic.action.proposal.schema.json",
        "agentic-action-proposal.v2",
    ),
}


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_fixture(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _schema_registry() -> Registry:
    registry = Registry()
    for path in SCHEMA_ROOT.glob("*.schema.json"):
        schema = _load_json(path)
        if "$id" in schema:
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
    return registry


def _load_conformance_module() -> ModuleType:
    path = ROOT / "tools" / "spec_conformance.py"
    spec = importlib.util.spec_from_file_location("gsp_spec_conformance", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_version_declares_integral_v030_publication() -> None:
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == "0.3.0"


def test_agentic_boundaries_are_registered_exactly_once() -> None:
    registry = _load_json(SCHEMA_ROOT / "schema-registry.json")
    by_name = {item["schema_name"]: item for item in registry["schemas"]}

    for contract_name, (filename, _version) in CONTRACTS.items():
        matching = [
            item for item in registry["schemas"] if item["schema_name"] == contract_name
        ]
        assert len(matching) == 1
        assert by_name[contract_name] == {
            "schema_name": contract_name,
            "schema_id": f"schema://contracts/{contract_name.replace('.', '-')}",
            "path": f"schemas/{filename}",
            "compatibility_class": "additive_compatible",
            "effective_at": "2026-08-23T00:00:00Z",
            "supersedes": [],
        }


@pytest.mark.parametrize("contract_name", CONTRACTS)
def test_agentic_schemas_are_valid_draft_2020_12(contract_name: str) -> None:
    filename, _version = CONTRACTS[contract_name]
    schema = _load_json(SCHEMA_ROOT / filename)
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["$id"] == f"schema://contracts/{contract_name.replace('.', '-')}"


@pytest.mark.parametrize("contract_name", CONTRACTS)
def test_each_agentic_boundary_has_two_valid_and_three_invalid_fixtures(
    contract_name: str,
) -> None:
    filename, _version = CONTRACTS[contract_name]
    stem = contract_name.replace(".", "_")
    expected = {
        f"{stem}__valid_min.yaml",
        f"{stem}__valid_full.yaml",
        f"{stem}__invalid_missing_required.yaml",
        f"{stem}__invalid_disposition_invariant.yaml",
        f"{stem}__invalid_reference.yaml",
    }
    assert {path.name for path in FIXTURE_ROOT.glob(f"{stem}__*.yaml")} == expected

    validator = Draft202012Validator(
        _load_json(SCHEMA_ROOT / filename), registry=_schema_registry()
    )
    for fixture_name in sorted(expected):
        fixture = _load_fixture(FIXTURE_ROOT / fixture_name)
        assert fixture["meta"]["category"] == "conformance"
        assert fixture["meta"]["expected_contracts"] == [contract_name]
        errors = list(validator.iter_errors(fixture["payload"]))
        if "__valid_" in fixture_name:
            assert errors == []
            assert "invalid_reason" not in fixture
        else:
            assert errors or fixture_name.endswith("__invalid_reference.yaml")
            assert fixture["invalid_reason"]


@pytest.mark.parametrize("contract_name", CONTRACTS)
def test_semantic_conformance_accepts_valid_and_rejects_cross_reference_fixture(
    contract_name: str,
) -> None:
    conformance = _load_conformance_module()
    stem = contract_name.replace(".", "_")
    valid = _load_fixture(FIXTURE_ROOT / f"{stem}__valid_full.yaml")["payload"]
    invalid = _load_fixture(FIXTURE_ROOT / f"{stem}__invalid_reference.yaml")[
        "payload"
    ]

    assert conformance.semantic_errors(contract_name, valid) == []
    assert conformance.semantic_errors(contract_name, invalid)


def test_semantic_conformance_closes_no_action_basis_mapping() -> None:
    conformance = _load_conformance_module()
    proposal = _load_fixture(
        FIXTURE_ROOT / "agentic_action_proposal__valid_full.yaml"
    )["payload"]

    wrong = json.loads(json.dumps(proposal))
    wrong["disposition"] = "escalate"
    wrong["decision_basis"][0]["basis_type"] = "missing_state"

    assert "escalate requires only authority_limit decision bases" in (
        conformance.semantic_errors("agentic.action.proposal", wrong)
    )


def test_semantic_conformance_closes_program_route_references() -> None:
    conformance = _load_conformance_module()
    program = _load_fixture(
        FIXTURE_ROOT / "agentic_action_program__valid_full.yaml"
    )["payload"]

    invalid = json.loads(json.dumps(program))
    invalid["recommended_route"]["citations"] = ["evidence:unknown"]

    assert "route citations must resolve to program evidence" in (
        conformance.semantic_errors("agentic.action.program", invalid)
    )


def test_complete_registry_and_inherited_contract_fixtures_replay() -> None:
    conformance = _load_conformance_module()
    assert conformance.verify_registry_and_contract_fixtures() == []
