import importlib
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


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
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_roots is None:
                os.environ.pop("AAS_LOCAL_AGENT_ROOTS", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ROOTS"] = prev_roots
