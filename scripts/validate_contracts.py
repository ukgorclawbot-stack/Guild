#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

import referencing
from jsonschema import FormatChecker, exceptions, validators


DEFAULT_SCHEMA_GLOB = "contracts/schema/**/*.json"
DEFAULT_SAMPLE_GLOB = "contracts/examples/**/*.sample.json"
DEFAULT_EXAMPLE_GLOB = "contracts/examples/**/*.example.json"


@dataclass(frozen=True)
class LoadedSchema:
    path: Path
    data: dict[str, Any]
    schema_name: str | None
    schema_version: str | None
    schema_id: str | None


@dataclass(frozen=True)
class FixtureValidationFailure:
    fixture_path: Path
    schema_path: Path | None
    reason: str
    pointer: str | None = None
    schema_pointer: str | None = None


def _escape_json_pointer(token: Any) -> str:
    return str(token).replace("~", "~0").replace("/", "~1")


def _to_json_pointer(tokens: Iterable[Any]) -> str:
    parts = [_escape_json_pointer(token) for token in tokens]
    return "/" + "/".join(parts) if parts else "/"


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _extract_contract_identity(schema: dict[str, Any]) -> tuple[str | None, str | None]:
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return None, None
    schema_name = properties.get("schemaName")
    schema_version = properties.get("schemaVersion")
    name = schema_name.get("const") if isinstance(schema_name, dict) else None
    version = schema_version.get("const") if isinstance(schema_version, dict) else None
    return name if isinstance(name, str) else None, version if isinstance(
        version, str
    ) else None


def discover_schemas(repo_root: Path, schema_glob: str) -> list[LoadedSchema]:
    schema_paths = sorted(repo_root.glob(schema_glob))
    schemas: list[LoadedSchema] = []
    for schema_path in schema_paths:
        payload = _read_json(schema_path)
        if not isinstance(payload, dict):
            raise ValueError(f"Schema root must be object: {schema_path}")
        schema_name, schema_version = _extract_contract_identity(payload)
        schema_id = payload.get("$id") if isinstance(payload.get("$id"), str) else None
        schemas.append(
            LoadedSchema(
                path=schema_path,
                data=payload,
                schema_name=schema_name,
                schema_version=schema_version,
                schema_id=schema_id,
            )
        )
    if not schemas:
        raise ValueError(f"No schema files discovered for pattern: {schema_glob}")
    return schemas


def _fixture_stem(fixture_path: Path) -> str | None:
    name = fixture_path.name
    for suffix in (".sample.json", ".example.json"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return None


def discover_fixtures(
    repo_root: Path, include_examples: bool, include_samples: bool
) -> list[Path]:
    fixture_paths: list[Path] = []
    if include_samples:
        fixture_paths.extend(sorted(repo_root.glob(DEFAULT_SAMPLE_GLOB)))
    if include_examples:
        fixture_paths.extend(sorted(repo_root.glob(DEFAULT_EXAMPLE_GLOB)))
    # Preserve deterministic ordering with de-dup.
    unique: dict[Path, None] = {}
    for path in fixture_paths:
        unique[path] = None
    ordered = list(unique.keys())
    if not ordered:
        requested = []
        if include_samples:
            requested.append(DEFAULT_SAMPLE_GLOB)
        if include_examples:
            requested.append(DEFAULT_EXAMPLE_GLOB)
        raise ValueError(f"No fixtures discovered for patterns: {', '.join(requested)}")
    return ordered


def build_schema_indexes(
    schemas: list[LoadedSchema],
) -> tuple[dict[tuple[str, str], LoadedSchema], dict[str, LoadedSchema]]:
    by_contract: dict[tuple[str, str], LoadedSchema] = {}
    by_filename: dict[str, LoadedSchema] = {}

    for schema in schemas:
        by_filename[schema.path.name] = schema
        if schema.schema_name and schema.schema_version:
            key = (schema.schema_name, schema.schema_version)
            if key in by_contract:
                first = by_contract[key].path
                raise ValueError(
                    "Duplicate schemaName/schemaVersion mapping for "
                    f"{key[0]} {key[1]}: {first} and {schema.path}"
                )
            by_contract[key] = schema
    return by_contract, by_filename


def build_ref_store(
    repo_root: Path, schemas: list[LoadedSchema]
) -> referencing.Registry[Any]:
    registry: referencing.Registry[Any] = referencing.Registry()

    # First pass: load all resources and store them by filename and absolute URI
    filename_to_resource = {}
    for schema in schemas:
        resource = referencing.Resource.from_contents(schema.data)
        filename_to_resource[schema.path.name] = resource

        # Absolute URI
        registry = registry.with_resource(schema.path.resolve().as_uri(), resource)
        # Global filename (for root-level $refs)
        registry = registry.with_resource(schema.path.name, resource)
        # URN
        registry = registry.with_resource(
            f"urn:aas:contract:{schema.path.name}", resource
        )
        # ID if present
        if schema.schema_id:
            registry = registry.with_resource(schema.schema_id, resource)

        try:
            relative_path = schema.path.relative_to(repo_root).as_posix()
            registry = registry.with_resource(relative_path, resource)
        except ValueError:
            pass

    # Second pass: cross-register relative $refs for schemas with $ids
    for schema in schemas:
        if not schema.schema_id:
            continue

        try:
            id_base = schema.schema_id.rsplit("/", 1)[0] + "/"

            def _find_refs(obj, seen=None):
                if seen is None:
                    seen = set()
                obj_id = id(obj)
                if obj_id in seen:
                    return
                seen.add(obj_id)

                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if (
                            k == "$ref"
                            and isinstance(v, str)
                            and not v.startswith("#")
                            and ":" not in v
                        ):
                            yield v
                        else:
                            yield from _find_refs(v, seen)
                elif isinstance(obj, list):
                    for item in obj:
                        yield from _find_refs(item, seen)

            # We need to resolve refs recursively for the schema
            # because some refs might be in sub-schemas that also have $ids.
            # But the primary issue is when a schema with $id refs a file.
            # That ref is relative to the $id base.

            # For 2020-12, even nested $ids change the base.
            # But for our simple flat directory, we can just ensure every schema
            # is reachable from every $id's base.
            for filename, resource in filename_to_resource.items():
                target_uri = id_base + filename
                registry = registry.with_resource(target_uri, resource)
        except Exception:
            pass

    return registry


def build_remote_ref_handler(
    schemas_by_filename: dict[str, LoadedSchema], registry: referencing.Registry[Any]
) -> referencing.Registry[Any]:
    updated_registry = registry
    for filename, schema in schemas_by_filename.items():
        # Pre-populate possible 'aas.local' URIs
        resource = referencing.Resource.from_contents(schema.data)
        for protocol in ("http", "https"):
            uri = f"{protocol}://aas.local/{filename}"
            updated_registry = updated_registry.with_resource(uri, resource)
    return updated_registry


def _resolve_schema_for_fixture(
    fixture: dict[str, Any],
    fixture_path: Path,
    schemas_by_contract: dict[tuple[str, str], LoadedSchema],
    schemas_by_filename: dict[str, LoadedSchema],
) -> LoadedSchema | None:
    schema_name = fixture.get("schemaName")
    schema_version = fixture.get("schemaVersion")
    if isinstance(schema_name, str) and isinstance(schema_version, str):
        found = schemas_by_contract.get((schema_name, schema_version))
        if found:
            return found

    stem = _fixture_stem(fixture_path)
    if not stem:
        return None
    return schemas_by_filename.get(f"{stem}.schema.json")


def validate_fixture(
    fixture_path: Path,
    schema: LoadedSchema,
    registry: referencing.Registry[Any],
) -> list[FixtureValidationFailure]:
    failures: list[FixtureValidationFailure] = []

    try:
        instance = _read_json(fixture_path)
    except json.JSONDecodeError as exc:
        failures.append(
            FixtureValidationFailure(
                fixture_path=fixture_path,
                schema_path=schema.path,
                reason=f"Invalid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})",
            )
        )
        return failures

    if not isinstance(instance, dict):
        failures.append(
            FixtureValidationFailure(
                fixture_path=fixture_path,
                schema_path=schema.path,
                reason="Fixture root must be a JSON object",
            )
        )
        return failures

    validator_cls = validators.validator_for(schema.data)
    validator_cls.check_schema(schema.data)

    # Scoped registry ensures the local schema's own ID and base URI are registered
    resource = referencing.Resource.from_contents(schema.data)
    scoped_registry = registry.with_resource(schema.path.resolve().as_uri(), resource)
    if schema.schema_id:
        scoped_registry = scoped_registry.with_resource(schema.schema_id, resource)

    validator = validator_cls(
        schema.data, registry=scoped_registry, format_checker=FormatChecker()
    )

    try:
        errors = sorted(
            validator.iter_errors(instance), key=lambda err: tuple(err.path)
        )
    except referencing.exceptions.Unresolvable as exc:
        failures.append(
            FixtureValidationFailure(
                fixture_path=fixture_path,
                schema_path=schema.path,
                reason=f"Reference resolution error: {exc}",
            )
        )
        return failures

    for err in errors:
        failures.append(
            FixtureValidationFailure(
                fixture_path=fixture_path,
                schema_path=schema.path,
                reason=err.message,
                pointer=_to_json_pointer(err.path),
                schema_pointer=_to_json_pointer(err.schema_path),
            )
        )
    return failures


def run_validation(
    *,
    repo_root: Path,
    include_examples: bool,
    include_samples: bool,
    schema_glob: str,
) -> int:
    schemas = discover_schemas(repo_root, schema_glob=schema_glob)
    fixtures = discover_fixtures(
        repo_root=repo_root,
        include_examples=include_examples,
        include_samples=include_samples,
    )
    schemas_by_contract, schemas_by_filename = build_schema_indexes(schemas)
    registry = build_ref_store(repo_root, schemas)
    registry = build_remote_ref_handler(schemas_by_filename, registry)

    all_failures: list[FixtureValidationFailure] = []
    validated_count = 0
    for fixture_path in fixtures:
        try:
            fixture_data = _read_json(fixture_path)
        except json.JSONDecodeError as exc:
            all_failures.append(
                FixtureValidationFailure(
                    fixture_path=fixture_path,
                    schema_path=None,
                    reason=f"Invalid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})",
                )
            )
            continue
        if not isinstance(fixture_data, dict):
            all_failures.append(
                FixtureValidationFailure(
                    fixture_path=fixture_path,
                    schema_path=None,
                    reason="Fixture root must be a JSON object",
                )
            )
            continue

        schema = _resolve_schema_for_fixture(
            fixture=fixture_data,
            fixture_path=fixture_path,
            schemas_by_contract=schemas_by_contract,
            schemas_by_filename=schemas_by_filename,
        )
        if not schema:
            all_failures.append(
                FixtureValidationFailure(
                    fixture_path=fixture_path,
                    schema_path=None,
                    reason=(
                        "Schema not found: requires schemaName/schemaVersion mapping or "
                        "matching '<name>.vN.schema.json' naming"
                    ),
                )
            )
            continue

        validated_count += 1
        all_failures.extend(
            validate_fixture(
                fixture_path=fixture_path,
                schema=schema,
                registry=registry,
            )
        )

    total = len(fixtures)
    failed_fixtures = len({failure.fixture_path for failure in all_failures})
    passed_fixtures = total - failed_fixtures

    print(
        "Validated fixtures: "
        f"total={total} passed={passed_fixtures} failed={failed_fixtures} "
        f"validated_with_schema={validated_count}"
    )
    if all_failures:
        print("Validation failures:")
        for failure in all_failures:
            schema_path = (
                str(failure.schema_path) if failure.schema_path else "unresolved"
            )
            print(f"- fixture: {failure.fixture_path}")
            print(f"  schema: {schema_path}")
            if failure.pointer:
                print(f"  instance_path: {failure.pointer}")
            if failure.schema_pointer:
                print(f"  schema_path: {failure.schema_pointer}")
            print(f"  error: {failure.reason}")
        return 1

    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Validate contract fixtures against JSON schemas."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=default_root,
        help=f"Repository root path (default: {default_root})",
    )
    parser.add_argument(
        "--schema-glob",
        default=DEFAULT_SCHEMA_GLOB,
        help=f"Glob for schema discovery (default: {DEFAULT_SCHEMA_GLOB})",
    )
    parser.add_argument(
        "--include-examples",
        action="store_true",
        help="Also validate '*.example.json' fixtures in contracts/examples.",
    )
    parser.add_argument(
        "--samples-only",
        action="store_true",
        help="Validate only '*.sample.json' fixtures (default behavior).",
    )
    parser.add_argument(
        "--examples-only",
        action="store_true",
        help="Validate only '*.example.json' fixtures.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.root.resolve()

    include_examples = bool(args.include_examples)
    include_samples = True

    if args.samples_only and args.examples_only:
        raise ValueError("--samples-only and --examples-only cannot be used together")
    if args.samples_only:
        include_examples = False
        include_samples = True
    if args.examples_only:
        include_examples = True
        include_samples = False

    return run_validation(
        repo_root=repo_root,
        include_examples=include_examples,
        include_samples=include_samples,
        schema_glob=args.schema_glob,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, exceptions.SchemaError) as exc:
        print(f"Contract validation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
