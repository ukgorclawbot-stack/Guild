import tempfile
from pathlib import Path


def test_inference_registry_scan_models_basic():
    from plugins.local_agent_host.inference_registry import scan_models

    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "models").mkdir(parents=True, exist_ok=True)
        (root / "models" / "a.gguf").write_bytes(b"x" * 10)
        (root / "models" / "b.safetensors").write_bytes(b"y" * 20)
        (root / "models" / "ignore.txt").write_text("nope", encoding="utf-8")

        entries, truncated = scan_models(
            roots=[str(root)],
            extensions=[".gguf", ".safetensors"],
            max_depth=3,
            max_entries=10,
        )
        assert truncated is False
        paths = sorted(e.path.replace("\\", "/") for e in entries)
        assert any(p.endswith("/a.gguf") for p in paths)
        assert any(p.endswith("/b.safetensors") for p in paths)
        assert not any(p.endswith("/ignore.txt") for p in paths)
