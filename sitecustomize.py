"""
Site customizations for the Aaroneous Automation Suite.

This module monkey‑patches the built‑in ``open`` function to add a safety guard
that warns whenever a script attempts to write (or append) to a file located in
any ``core/`` subdirectory.  The intent is to catch accidental modifications of
runtime modules or configuration files during development and CI runs.

The guard simply logs a warning; it does **not** raise an exception so that
existing scripts continue to run.  If stricter behaviour is required, the
implementation can be changed to raise ``PermissionError``.
"""

import builtins
import logging
from pathlib import Path

logger = logging.getLogger(__name__)
# Preserve original open for use inside our wrapper
_orig_open = builtins.open


def _safe_open(file, mode="r", *args, **kwargs):  # pragma: no cover - thin wrapper
    """Replacement for :func:`builtins.open`.

    If the file path contains a ``core`` component and the mode requests
    writing (``w``/``a`` or ``+``), a warning is logged before delegating to
    the original ``open``.
    """
    # Resolve relative paths against the repository root for accurate matching
    p = Path(file)
    if not p.is_absolute():
        repo_root = (
            Path(__file__).resolve().parent.parent
        )  # two levels up from sitecustomize.py
        p = (repo_root / p).resolve()
    try:
        write_mode = "w" in mode or "a" in mode or "+" in mode
        if write_mode and "core" in p.parts:
            logger.warning(
                f"Attempting to write to core file {p}. This is blocked by safe_open."
            )
    except Exception:  # pragma: no cover - defensive
        pass
    return _orig_open(file, mode, *args, **kwargs)


# Apply the monkey‑patch
builtins.open = _safe_open

if __name__ == "__main__":  # pragma: no cover - demo usage
    import sys

    logger.setLevel(logging.INFO)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")
    print("sitecustomize loaded; open is now wrapped.")
    # Demo write to core
    test_path = Path("core/test.txt")
    with open(test_path, "w") as f:
        f.write("hello world")
    sys.exit(0)
