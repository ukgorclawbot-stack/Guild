import sys
from typing import Optional

def _safe_text(value: Optional[str]) -> str:
    if value is None:
        return ""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        value.encode(encoding)
        return value
    except Exception:
        return value.encode(encoding, errors="replace").decode(
            encoding, errors="replace"
        )
