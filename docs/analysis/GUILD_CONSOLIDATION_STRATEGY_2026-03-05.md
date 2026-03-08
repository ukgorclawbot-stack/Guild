# Guild Repository Architecture - FINAL DECISION - 2026-03-05

## DECISION: Guild-standalone ELIMINATED

**ONLY ONE Guild repository:**
```
GitHub (source-of-truth)
└── https://github.com/Aarogaming/Guild.git

Local (AAS structure - ONLY):
└── AaroneousAutomationSuite/
    └── Guild/ (submodule reference)
```

**Working Repository:**
- ✅ **`AaroneousAutomationSuite/Guild/`** → THE ONLY Guild repository
- ❌ **`Guild-standalone/`** → DELETED (never to be recreated)

---

## All Development Work

**Guild features:**
```bash
# Work ONLY in AAS parent structure
cd AaroneousAutomationSuite/Guild/
python3 -m pytest tests/
git commit
git push  # Updates GitHub Guild repo
```

**AAS hub features:**
```bash
cd AaroneousAutomationSuite/
python3 -m pytest tests/
git commit
git push
```

**NEVER:**
- Create sibling repos (Guild-standalone, Library-standalone, etc.)
- Work outside AaroneousAutomationSuite/ parent structure
- Maintain parallel clones

All 8 repos managed exclusively via AAS submodules.
