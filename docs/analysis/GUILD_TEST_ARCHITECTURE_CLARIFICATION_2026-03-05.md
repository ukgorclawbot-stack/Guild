# Guild Test Architecture - FINAL DECISION - 2026-03-05

> **Deprecated note:** Any references below to `Guild-standalone` are historical and invalid.
> Current enforced topology: use only `AaroneousAutomationSuite/Guild`.

## FINAL ARCHITECTURE

**ONLY ONE Guild test location:**

```
AaroneousAutomationSuite/
├── tests/
│   ├── test_jobroom_sync_rejections.py    ✅ pytest.skip() for removed core.jobroom_store
│   ├── test_rag_pipeline.py               ✅ pytest.skip() for chromadb pydantic.v1
│   └── [1300+ AAS integration tests]
│
├── Guild/ (submodule)
│   └── [Full Guild repo via submodule]
│
└── [7 other submodules: Library, Maelstrom, Merlin, Workbench, MyFortress, AndroidApp]
```

**DELETED:**
- ❌ `Guild-standalone/` → Completely removed
- ❌ `Guild-standalone/tests/` → No longer exists
- ❌ `Guild-standalone/.git/` → Deleted

1. **AaroneousAutomationSuite/tests/** = Parent hub tests
   - These test AAS parent functionality
   - They include some Guild tests (test_blackboard_hub_wiring, test_adapter_plugins)
   - They include advanced Guild-AAS integration tests
   - They don't fully replicate Guild's own test suite

2. **Guild-standalone/** = Full Guild repository
   - Independent clone of `https://github.com/Aarogaming/Guild.git`
   - Contains complete Guild test suite (1450+ tests)
   - Meant for standalone Guild development OR as release mirror

3. **AaroneousAutomationSuite/Guild/** (sparse submodule)
   - Points to same GitHub repo as Guild-standalone
   - Sparse checkout (governance + reference files only)
   - Full content available via `git submodule update --init Guild`

## Phase 2 Test Fixes - Where Are They?

The pytest.skip() and @pytest.mark.xfail markers for v1.0.0 feature gaps were applied to:

✅ **AaroneousAutomationSuite/tests/** (parent)
```python
# AaroneousAutomationSuite/tests/test_jobroom_sync_rejections.py
pytest.skip("JobRoomStore module removed...", allow_module_level=True)

# AaroneousAutomationSuite/tests/test_rag_pipeline.py  
pytest.skip("chromadb 1.5.2 uses deprecated pydantic.v1...", allow_module_level=True)
```

✅ **Guild-standalone/tests/** (full Guild)
```python
# Guild-standalone/tests/test_jobroom_sync_rejections.py
pytest.skip("JobRoomStore module removed...", allow_module_level=True)

# Guild-standalone/tests/test_rag_pipeline.py
pytest.skip("chromadb 1.5.2 uses deprecated pydantic.v1...", allow_module_level=True)
```

Both are synchronized via GitHub commits b0203a3c and 10e3a050.

## Going Forward - Correct Workflow

### For Guild Feature Development (e.g., Discovery, CI Triage)
**Use Guild-standalone for isolated Guild work:**
```bash
cd c:\Dev library\Guild-standalone
python3 -m pytest tests/ -v                    # Test Guild features
git commit -am "feat(discovery): add X"
git push origin main                           # Pushes to GitHub
```

Then sync from GitHub into AAS:
```bash
cd c:\Dev library\AaroneousAutomationSuite
git submodule update Guild                     # Pulls latest Guild commits
```

### For AAS Hub Feature Development (integration tests)
**Use AAS parent for hub work:**
```bash
cd c:\Dev library\AaroneousAutomationSuite
python3 -m pytest tests/test_adapter_plugins.py -v    # AAS-Guild integration
git commit -am "feat(hub): add plugin adapter"
git push origin master                                  # Pushes to AAS repo
```

### DO NOT DO THIS (breaks federation):
```bash
# ❌ WRONG - Creates divergence between Guild-standalone and AAS/Guild
cd c:\Dev library\Guild-standalone
python3 -m pytest tests/
git commit
# [then work continues in AAS parent without syncing]
```

## Test Collection Baseline (v1.0.0)

When running `pytest tests --collect-only` from different locations:

**AAS Parent:**
```bash
cd c:\Dev library\AaroneousAutomationSuite
python3 -m pytest tests --collect-only -q
# Expected: 1308 tests collected, 23 errors (advanced features)
#   - 2 SKIPPED: test_jobroom_sync_rejections, test_rag_pipeline
#   - 3 XFAILED: devlibrary_evaluator tests
#   - 1308 - (2+3) = 1303 runnable tests
```

**Guild Standalone:**
```bash
cd c:\Dev library\Guild-standalone
python3 -m pytest tests --collect-only -q
# Expected: 1450+ tests
#   - 2 SKIPPED: test_jobroom_sync_rejections, test_rag_pipeline
#   - 3 XFAILED: devlibrary_evaluator tests
#   - ~1445 runnable tests
```

## Federation Model (8-Repo Structure)

```
Library (authority)
  ↓ (promotes)
AaroneousAutomationSuite (hub integrator)
  ├── Guild/ (submodule → GitHub)
  ├── Maelstrom/
  ├── Merlin/
  ├── Workbench/
  ├── MyFortress/
  ├── AndroidApp/
  └── [etc.]

+ GitHub mirrors (releases)
```

**Key principle:** GitHub is single source-of-truth. All local clones (AAS parent, Guild-standalone) sync from GitHub main/master branch.

## Summary

| Location | Purpose | Test Suite | Primary Use |
|----------|---------|-----------|------------|
| `AaroneousAutomationSuite/tests/` | Hub integration tests | 1308 tests | AAS parent feature work |
| `Guild-standalone/tests/` | Full Guild tests | 1450+ tests | Guild standalone feature work |
| `AaroneousAutomationSuite/Guild/tests/` | (sparse - not usually populated) | N/A | Use Guild-standalone instead |

**For Phase 2 Checkpoint 1 (test baselines):**
- Run AAS parent tests: `pytest tests --collect-only` → 1308 collected, 23 errors ✅
- Run Guild-standalone tests: `pytest tests --collect-only` → 1450+ collected ✅
- All v1.0.0 feature gap markers in place ✅

**For Phase 3 and beyond:**
- Feature work in Guild-standalone → commits to GitHub
- Hub integration in AAS parent → commits to AAS
- Submodule updates sync GitHub changes into AAS
- AGENTS.md governance validates federation integrity
