import importlib
import json
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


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


def test_local_agent_inference_models_recommend_prefers_embedding_model():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        # Fake models
        (root / "nomic-embed-text-v1.5.Q4_K_M.gguf").write_bytes(b"x")
        (root / "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf").write_bytes(b"y")

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_roots = os.environ.get("AAS_LOCAL_AGENT_ROOTS")
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_ROOTS"] = str(root)

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            resp = client.post(
                "/inference/models/recommend",
                json={
                    "purpose": "both",
                    "prefer": "small",
                    "roots": [str(root)],
                    "extensions": [".gguf"],
                },
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("schemaName") == "InferenceModelsRecommendResult"
            recs = payload.get("recommendations") or []
            assert any(r.get("purpose") == "embeddings" for r in recs)
            emb = next(r for r in recs if r.get("purpose") == "embeddings")
            assert "nomic-embed" in (emb.get("modelId") or "").lower()

            schema = _load_schema("inference-models-recommend-result.v1.schema.json")
            _validate(schema, payload)
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_roots is None:
                os.environ.pop("AAS_LOCAL_AGENT_ROOTS", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ROOTS"] = prev_roots
