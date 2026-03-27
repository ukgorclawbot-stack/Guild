# Operator Card: pkt-sample-test-002-continuation

- **Objective**: Verify continuation packet support in the builder.
- **Lane**: Lane A
- **Packet ID**: `pkt-sample-test-002-continuation`
- **Date**: 2026-03-22

## Execution Command

```powershell
Get-Content ".\docs\planning\prompting\packs\2026-03-22\pkt-sample-test-002-continuation\gemini_prompt.md" -Raw | gemini
```

## Verification Checklist

- [ ] Files changed are within scope
- [ ] Validation commands pass
- [ ] No secrets leaked
