from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROOT = ROOT / "core" / "gsp" / "schemas"
FIXTURE_ROOT = ROOT / "core" / "gsp" / "fixtures" / "conformance"
CONTRACT_FIXTURE_ROOT = ROOT / "core" / "gsp" / "fixtures" / "contracts"

CONTRACT_PATHS = {
    "agentic.action.program": "agentic.action.program.schema.json",
    "deterministic.agentic.route": "deterministic.agentic.route.schema.json",
    "agentic.action.proposal": "agentic.action.proposal.schema.json",
}


def _ids(items: list[dict[str, Any]], key: str) -> set[str]:
    return {str(item.get(key, "")) for item in items if str(item.get(key, ""))}


def _basis_mapping_errors(payload: dict[str, Any]) -> list[str]:
    disposition = str(payload.get("disposition", ""))
    basis_types = {
        str(item.get("basis_type", "")) for item in payload.get("decision_basis", [])
    }
    allowed = {
        "clarify": {"missing_state"},
        "abstain": {"prohibition", "authority_limit"},
        "escalate": {"authority_limit"},
    }
    if disposition in allowed and (
        not basis_types or not basis_types.issubset(allowed[disposition])
    ):
        if disposition == "clarify":
            return ["clarify requires only missing_state decision bases"]
        if disposition == "abstain":
            return ["abstain requires prohibition or authority_limit decision bases"]
        return ["escalate requires only authority_limit decision bases"]
    if disposition in {"act", "plan"} and basis_types:
        return ["action dispositions cannot carry decision bases"]
    return []


def _route_like_errors(payload: dict[str, Any]) -> list[str]:
    errors = _basis_mapping_errors(payload)
    actions = payload.get("actions", [])
    bases = payload.get("decision_basis", [])
    citations = set(payload.get("citations", []))
    state_refs = set(payload.get("state_refs", []))

    basis_evidence = {
        str(evidence_id)
        for basis in bases
        for evidence_id in basis.get("evidence_ids", [])
    }
    action_evidence = {
        str(evidence_id)
        for action in actions
        for evidence_id in action.get("evidence_ids", [])
    }
    basis_state = {
        str(state_ref)
        for basis in bases
        for state_ref in basis.get("state_refs", [])
    }
    action_state = {
        str(state_ref)
        for action in actions
        for state_ref in action.get("state_refs", [])
    }
    if not basis_evidence.issubset(citations):
        errors.append("decision basis evidence must be declared in citations")
    if not action_evidence.issubset(citations):
        errors.append("action evidence must be declared in citations")
    if not basis_state.issubset(state_refs):
        errors.append("decision basis state refs must be declared in state_refs")
    if not action_state.issubset(state_refs):
        errors.append("action state refs must be declared in state_refs")
    if "required_action_count" in payload and payload.get("required_action_count") != len(
        actions
    ):
        errors.append("required_action_count must equal actions length")
    return errors


def _program_errors(payload: dict[str, Any]) -> list[str]:
    route = payload.get("recommended_route", {})
    errors = _route_like_errors(route)
    decision_evidence = _ids(payload.get("decision_evidence", []), "evidence_id")
    state_evidence = {
        str(item.get("evidence_id", ""))
        for fact in payload.get("state_facts", [])
        for item in fact.get("provenance", [])
        if str(item.get("evidence_id", ""))
    }
    evidence_universe = decision_evidence | state_evidence
    if not set(route.get("citations", [])).issubset(evidence_universe):
        errors.append("route citations must resolve to program evidence")

    state_universe = _ids(payload.get("state_facts", []), "state_ref")
    if not set(route.get("state_refs", [])).issubset(state_universe):
        errors.append("route state refs must resolve to program state facts")

    tool_universe = _ids(payload.get("tool_candidates", []), "name")
    route_tools = {str(item.get("tool", "")) for item in route.get("actions", [])}
    if not route_tools.issubset(tool_universe):
        errors.append("route tools must resolve to program tool candidates")

    if len(decision_evidence) != len(payload.get("decision_evidence", [])):
        errors.append("decision evidence ids must be unique and non-empty")
    if len(state_universe) != len(payload.get("state_facts", [])):
        errors.append("state refs must be unique and non-empty")
    return errors


def semantic_errors(contract_name: str, payload: dict[str, Any]) -> list[str]:
    if contract_name == "agentic.action.program":
        return _program_errors(payload)
    if contract_name in {
        "deterministic.agentic.route",
        "agentic.action.proposal",
    }:
        return _route_like_errors(payload)
    return [f"unknown contract: {contract_name}"]


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _registry() -> Registry:
    registry = Registry()
    for path in SCHEMA_ROOT.glob("*.schema.json"):
        schema = _load_json(path)
        resource = Resource.from_contents(schema)
        registry = registry.with_resource(path.resolve().as_uri(), resource)
        registry = registry.with_resource(path.name, resource)
        registry = registry.with_resource(
            f"schema://contracts/{path.name}", resource
        )
        if "$id" in schema:
            registry = registry.with_resource(schema["$id"], resource)
    return registry


def _validator_for(
    path: Path, schema: dict[str, Any], registry: Registry
) -> Draft202012Validator:
    effective = copy.deepcopy(schema)
    effective.setdefault("$id", path.resolve().as_uri())
    return Draft202012Validator(effective, registry=registry)


def verify_registry_and_contract_fixtures() -> list[str]:
    errors: list[str] = []
    registry_payload = _load_json(SCHEMA_ROOT / "schema-registry.json")
    registry_schema = _load_json(SCHEMA_ROOT / "schema-registry.schema.json")
    for error in Draft202012Validator(registry_schema).iter_errors(registry_payload):
        errors.append(f"schema-registry.json: {error.message}")

    entries = registry_payload.get("schemas", [])
    for field in ("schema_name", "schema_id", "path"):
        values = [str(item.get(field, "")) for item in entries]
        if len(values) != len(set(values)):
            errors.append(f"schema registry contains duplicate {field}")

    resolution_root = ROOT / registry_payload.get("resolution_base", "")
    schema_registry = _registry()
    for entry in entries:
        contract_name = str(entry.get("schema_name", ""))
        schema_path = resolution_root / str(entry.get("path", ""))
        if not schema_path.is_file():
            errors.append(f"{contract_name}: registered schema path is missing")
            continue
        schema = _load_json(schema_path)
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:  # pragma: no cover - defensive CLI reporting
            errors.append(f"{contract_name}: invalid registered schema: {exc}")
            continue

        stem = contract_name.replace(".", "_").replace("-", "_")
        fixtures = sorted(CONTRACT_FIXTURE_ROOT.glob(f"{stem}__*.yaml"))
        if not fixtures:
            continue
        expected_names = {
            f"{stem}__valid_min.yaml",
            f"{stem}__valid_full.yaml",
            f"{stem}__invalid_missing_required.yaml",
            f"{stem}__invalid_additional_property.yaml",
            f"{stem}__invalid_wrong_type.yaml",
        }
        actual_names = {path.name for path in fixtures}
        if actual_names != expected_names:
            errors.append(f"{contract_name}: fixture set is incomplete or unexpected")
        validator = _validator_for(schema_path, schema, schema_registry)
        for path in fixtures:
            fixture = yaml.safe_load(path.read_text(encoding="utf-8"))
            if fixture.get("meta", {}).get("expected_contracts") != [contract_name]:
                errors.append(f"{path.name}: expected_contracts mismatch")
            schema_errors = list(validator.iter_errors(fixture.get("payload")))
            if "__valid_" in path.name and schema_errors:
                errors.append(f"{path.name}: expected valid payload")
            if "__invalid_" in path.name and not schema_errors:
                errors.append(f"{path.name}: expected schema rejection")
            if "__invalid_" in path.name and not fixture.get("invalid_reason"):
                errors.append(f"{path.name}: invalid_reason is required")
    return errors


def verify() -> list[str]:
    errors = verify_registry_and_contract_fixtures()
    registry = _registry()
    for contract_name, filename in CONTRACT_PATHS.items():
        schema = _load_json(SCHEMA_ROOT / filename)
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:  # pragma: no cover - defensive CLI reporting
            errors.append(f"{contract_name}: invalid schema: {exc}")
            continue
        validator = _validator_for(SCHEMA_ROOT / filename, schema, registry)
        stem = contract_name.replace(".", "_")
        for path in sorted(FIXTURE_ROOT.glob(f"{stem}__*.yaml")):
            fixture = yaml.safe_load(path.read_text(encoding="utf-8"))
            schema_errors = list(validator.iter_errors(fixture["payload"]))
            semantic = semantic_errors(contract_name, fixture["payload"])
            if "__valid_" in path.name and (schema_errors or semantic):
                errors.append(
                    f"{path.name}: expected valid; schema={len(schema_errors)}; "
                    f"semantic={semantic}"
                )
            if path.name.endswith("__invalid_reference.yaml") and (
                schema_errors or not semantic
            ):
                errors.append(
                    f"{path.name}: expected schema-valid semantic rejection"
                )
            if "__invalid_" in path.name and not path.name.endswith(
                "__invalid_reference.yaml"
            ) and not schema_errors:
                errors.append(f"{path.name}: expected schema rejection")
    return errors


def main() -> int:
    errors = verify()
    registered_count = len(
        _load_json(SCHEMA_ROOT / "schema-registry.json").get("schemas", [])
    )
    print(
        json.dumps(
            {
                "status": "pass" if not errors else "fail",
                "contracts": sorted(CONTRACT_PATHS),
                "registered_schema_count": registered_count,
                "contract_fixture_count": len(
                    list(CONTRACT_FIXTURE_ROOT.glob("*.yaml"))
                ),
                "agentic_conformance_fixture_count": len(
                    list(FIXTURE_ROOT.glob("*.yaml"))
                ),
                "errors": errors,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
