from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple


def _run_git(args: Sequence[str]) -> bytes:
    return subprocess.check_output(["git", *args])


def _git_ref_exists(ref: str) -> bool:
    try:
        subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def _default_base_ref() -> str:
    # Prefer the remote default branch if available.
    for ref in ("origin/HEAD", "origin/master", "origin/main"):
        if _git_ref_exists(ref):
            return ref
    # Fallback: local main/master.
    for ref in ("master", "main"):
        if _git_ref_exists(ref):
            return ref
    # Last resort: previous commit.
    if _git_ref_exists("HEAD~1"):
        return "HEAD~1"
    return "HEAD"


def _changed_paths(base: str, head: str) -> List[str]:
    out = _run_git(["diff", "--name-only", "-z", f"{base}...{head}"])
    if not out:
        return []
    parts = out.split(b"\x00")
    return [p.decode("utf-8", errors="replace") for p in parts if p]


def _plugin_names_from_paths(paths: Iterable[str], plugins_root: str) -> Set[str]:
    root_prefix = plugins_root.rstrip("/") + "/"
    names: Set[str] = set()
    for p in paths:
        if not p.startswith(root_prefix):
            continue
        rest = p[len(root_prefix) :]
        if not rest:
            continue
        name = rest.split("/", 1)[0].strip()
        if not name:
            continue
        if name.startswith(".") or name.startswith("_"):
            continue
        if name == "__pycache__":
            continue
        names.add(name)
    return names


def _read_json(path: Path) -> Dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _find_manifest(plugin_dir: Path) -> Optional[Path]:
    for name in ("aas-plugin.json", "plugin.manifest.json", "manifest.json"):
        candidate = plugin_dir / name
        if candidate.exists():
            return candidate
    return None


def _entry_from_manifest(raw: Dict[str, object]) -> Optional[str]:
    for key in ("entry", "entry_point", "path"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _looks_like_module_ref(entry: str) -> bool:
    # Treat `package.module:callable` as module refs, not file paths.
    if "/" in entry or "\\" in entry:
        return False
    return ":" in entry


def _resolve_entry_files(plugin_dir: Path, entry: Optional[str]) -> List[Path]:
    if not entry:
        candidate = plugin_dir / "plugin.py"
        return [candidate] if candidate.exists() else []

    if _looks_like_module_ref(entry):
        # We intentionally do not import module refs in this smoke test.
        return []

    candidate = plugin_dir / entry
    if candidate.exists():
        return [candidate]

    # Common fallback.
    fallback = plugin_dir / "plugin.py"
    return [fallback] if fallback.exists() else []


def _py_compile(paths: Iterable[Path]) -> List[Tuple[Path, str]]:
    import py_compile

    failures: List[Tuple[Path, str]] = []
    for p in paths:
        try:
            py_compile.compile(str(p), doraise=True)
        except Exception as exc:
            failures.append((p, str(exc)))
    return failures


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a lightweight smoke check for plugins changed vs a base ref."
    )
    parser.add_argument(
        "--base",
        default=None,
        help="Git ref to diff against (default: origin/HEAD -> origin/master -> origin/main).",
    )
    parser.add_argument(
        "--head",
        default="HEAD",
        help="Git ref to treat as HEAD (default: HEAD).",
    )
    parser.add_argument(
        "--plugins-root",
        default="plugins",
        help="Plugins root directory (default: plugins).",
    )
    args = parser.parse_args(argv)

    base = str(args.base).strip() if args.base else _default_base_ref()
    head = str(args.head).strip() if args.head else "HEAD"
    plugins_root = str(args.plugins_root).strip() or "plugins"

    changed = _changed_paths(base, head)
    plugin_names = sorted(_plugin_names_from_paths(changed, plugins_root))
    if not plugin_names:
        print(f"[OK] No changed plugins detected vs {base}.")
        return 0

    root = Path(plugins_root)
    missing: List[str] = []
    bad_manifest: List[Tuple[str, str]] = []
    missing_entry: List[str] = []
    compile_failures: List[Tuple[str, Path, str]] = []

    for name in plugin_names:
        plugin_dir = root / name
        if not plugin_dir.exists() or not plugin_dir.is_dir():
            missing.append(name)
            continue

        manifest_path = _find_manifest(plugin_dir)
        if not manifest_path:
            missing_entry.append(f"{name}: missing manifest.json")
            continue

        try:
            raw = _read_json(manifest_path)
        except Exception as exc:
            bad_manifest.append((name, f"{manifest_path.name}: {exc}"))
            continue

        entry = _entry_from_manifest(raw) or "plugin.py"
        entry_files = _resolve_entry_files(plugin_dir, entry)
        if not entry_files and not _looks_like_module_ref(entry):
            missing_entry.append(f"{name}: entry not found ({entry})")
            continue

        # Compile changed python files for this plugin if possible.
        changed_py = [
            Path(p)
            for p in changed
            if p.startswith(plugins_root.rstrip("/") + f"/{name}/")
            and p.endswith(".py")
        ]
        compile_targets = entry_files
        if changed_py:
            compile_targets = sorted({*entry_files, *changed_py})
        for path, err in _py_compile(compile_targets):
            compile_failures.append((name, path, err))

    ok = not (missing or bad_manifest or missing_entry or compile_failures)
    print(f"[INFO] Base: {base}")
    print(f"[INFO] Changed plugins: {', '.join(plugin_names)}")

    if missing:
        print("[ERROR] Missing plugin directories:")
        for n in missing:
            print(f"  - {n}")

    if bad_manifest:
        print("[ERROR] Unreadable manifests:")
        for n, detail in bad_manifest:
            print(f"  - {n}: {detail}")

    if missing_entry:
        print("[ERROR] Missing entry points:")
        for item in missing_entry:
            print(f"  - {item}")

    if compile_failures:
        print("[ERROR] Python compile failures:")
        for n, path, detail in compile_failures[:25]:
            rel = str(path).replace("\\", "/")
            print(f"  - {n}: {rel}: {detail}")
        if len(compile_failures) > 25:
            print(f"  ... ({len(compile_failures) - 25} more)")

    if ok:
        print("[OK] Changed plugins smoke passed.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
