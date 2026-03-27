# Operator Card: pkt-sample-test-001

- **Objective**: Verify the prompt pack builder works as intended with a full schema-valid payload.
- **Lane**: Lane A
- **Packet ID**: `pkt-sample-test-001`
- **Date**: 2026-03-22

## Execution Command

```powershell
Get-Content ".\docs\planning\prompting\packs\2026-03-22\pkt-sample-test-001\gemini_prompt.md" -Raw | gemini
```

## Verification Checklist

- [ ] Files changed are within scope
- [ ] Validation commands pass
- [ ] No secrets leaked
