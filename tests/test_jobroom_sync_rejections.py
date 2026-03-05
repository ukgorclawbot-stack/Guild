import json
import tempfile
from pathlib import Path

import pytest

pytest.skip(
    "JobRoomStore module removed in standalone promotion refactor (commit a37593cb). "
    "Test requires core.jobroom_store implementation to be restored. "
    "Tracked for Phase 3 feature restoration.",
    allow_module_level=True,
)


def _load_schema(name: str) -> dict:
    root = Path(__file__).resolve().parents[1]
    path = root / "contracts" / "schema" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _schema_store() -> dict:
    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "contracts" / "schema"

    schemas: dict[str, dict] = {}
    for p in schema_dir.glob("*.schema.json"):
        try:
            schemas[p.name] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue

    store: dict[str, dict] = {}
    for filename, schema in schemas.items():
        store[str(schema_dir / filename)] = schema
        store[(schema_dir / filename).as_uri()] = schema
        sid = schema.get("$id")
        if isinstance(sid, str) and sid.strip():
            store[sid.strip()] = schema

    for schema in schemas.values():
        sid = schema.get("$id")
        if not isinstance(sid, str) or not sid.strip():
            continue
        base_dir = sid.strip().rsplit("/", 1)[0] + "/"
        for filename, target in schemas.items():
            store[base_dir + filename] = target

    return store


def _validate(schema: dict, instance: dict) -> None:
    import jsonschema
    from jsonschema import validators

    Validator = validators.validator_for(schema)
    Validator.check_schema(schema)
    resolver = jsonschema.RefResolver.from_schema(schema, store=_schema_store())
    Validator(schema, resolver=resolver).validate(instance)


def test_jobroom_sync_rejection_contracts_and_reason_codes() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
        db_path = Path(temp_dir) / "jobroom.sqlite3"
        store = JobRoomStore(db_path)

        job_id = "job-phase3-sync"
        store.append_event(
            job_id=job_id,
            event_type="JobRoomCreated",
            payload={
                "title": "Phase 3",
                "objective": "Sync protocol",
                "state": "open",
            },
            idempotency_key="phase3:create:1",
        )

        accepted = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-001",
            idempotency_key="android:phase3:1",
            event_type="PlanDrafted",
            payload={"summary": "Draft initial plan"},
            source_sequence=1,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
        )
        assert accepted.accepted is True
        assert accepted.accepted_event is not None

        duplicate = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-001",
            idempotency_key="android:phase3:1",
            event_type="PlanDrafted",
            payload={"summary": "Draft initial plan"},
            source_sequence=1,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
        )
        assert duplicate.accepted is False
        assert duplicate.reason_code == "DUPLICATE"

        out_of_order = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-003",
            idempotency_key="android:phase3:3",
            event_type="PlanRevised",
            payload={"summary": "skip seq"},
            source_sequence=3,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
        )
        assert out_of_order.accepted is False
        assert out_of_order.reason_code == "OUT_OF_ORDER"
        assert out_of_order.rewrite_suggested is not None

        schema_mismatch = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-002a",
            idempotency_key="android:phase3:2a",
            event_type="PlanRevised",
            payload={"summary": "wrong schema version"},
            source_sequence=2,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
            schema_version="9.9.9",
        )
        assert schema_mismatch.accepted is False
        assert schema_mismatch.reason_code == "SCHEMA_VERSION_MISMATCH"

        safety_violation = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-002b",
            idempotency_key="android:phase3:2b",
            event_type="CommandProposed",
            payload={"command": "rm -rf /"},
            source_sequence=2,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
        )
        assert safety_violation.accepted is False
        assert safety_violation.reason_code == "SAFETY_VIOLATION"

        permission_denied = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-002c",
            idempotency_key="android:phase3:2c",
            event_type="PlanRevised",
            payload={"summary": "invalid source plane"},
            source_sequence=2,
            source_plane="ios",
            actor={"actorType": "device", "actorId": "ios.phone", "role": "operator"},
        )
        assert permission_denied.accepted is False
        assert permission_denied.reason_code == "PERMISSION_DENIED"

        store.append_event(
            job_id=job_id,
            event_type="WorkPacketStateSet",
            payload={"state": "done"},
            idempotency_key="hub:set-done",
        )

        state_conflict = store.ingest_client_event(
            job_id=job_id,
            client_event_id="android-002d",
            idempotency_key="android:phase3:2d",
            event_type="PlanRevised",
            payload={"summary": "after completion"},
            source_sequence=2,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
        )
        assert state_conflict.accepted is False
        assert state_conflict.reason_code == "STATE_CONFLICT"

        unknown_job = store.ingest_client_event(
            job_id="job-phase3-unknown",
            client_event_id="android-unknown-001",
            idempotency_key="android:unknown:1",
            event_type="PlanDrafted",
            payload={"summary": "unknown room"},
            source_sequence=1,
            source_plane="android",
            actor={
                "actorType": "device",
                "actorId": "android.pixel",
                "role": "operator",
            },
        )
        assert unknown_job.accepted is False
        assert unknown_job.reason_code == "UNKNOWN_JOB"

        rejected_schema = _load_schema("rejected-event.v1.schema.json")
        rewrite_schema = _load_schema("rewrite-suggested.v1.schema.json")

        rejection_results = [
            duplicate,
            out_of_order,
            schema_mismatch,
            safety_violation,
            permission_denied,
            state_conflict,
            unknown_job,
        ]
        for result in rejection_results:
            assert result.rejected_event is not None
            _validate(rejected_schema, result.rejected_event)
            assert result.rewrite_suggested is not None
            _validate(rewrite_schema, result.rewrite_suggested)

        events = store.list_events(job_id)
        event_types = [str(event.get("eventType") or "") for event in events]
        assert "RejectedEvent" in event_types
        assert "RewriteSuggested" in event_types
