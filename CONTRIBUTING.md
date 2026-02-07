# Contributing

Thanks for helping improve Aaroneous Automation Suite (AAS).

## Where To Start

- Quick start (run the Hub): `docs/START_HERE.md`
- Project index: `docs/INDEX.md`
- Engineering boundaries (agents + module rules): `docs/AGENTS.md`

## Repo Architecture (Short Version)

- `core/` is the control plane (kernel)
- `plugins/` are the data plane (capabilities)
- Submodules (Merlin, MyFortress, Maelstrom, AndroidApp, Library, Workbench)
  integrate via versioned APIs/contracts (avoid internal cross-imports)

## Changes We Prefer

- Small, reviewable PRs with a clear intent
- Additive/backwards-compatible schema changes (new versions for breaking changes)
- Tests for new behavior, and contract example updates when schemas change

## Local Checks

Recommended baseline before opening a PR:

```bash
python -m pytest
```

If you touched contracts or schemas:

```powershell
eng/validate-contracts.ps1
```

If you touched formatting/linting-sensitive code, run the repo's configured tools
(see `.pre-commit-config.yaml` and `pyproject.toml`).

## Security

- Never commit secrets (`.env`, keys, tokens). See `.gitignore` and `docs/SECURITY_GUIDELINES.md`.
- Avoid committing large artifacts/logs; keep generated output in ignored paths.
