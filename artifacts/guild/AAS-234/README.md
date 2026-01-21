# AAS-234: Create Code Generator Module

- Added `core/automation/codegenerator.py` with request/result models and OpenAI-compatible generation logic.
- Exposed the new module via `core/automation/__init__.py` for easy import.
- Included JSON-only response contract and safe parsing to keep outputs structured.

## Files
- core/automation/codegenerator.py
- core/automation/__init__.py
