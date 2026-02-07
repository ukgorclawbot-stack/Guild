param(
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$Args
)

$root = Split-Path -Parent $PSScriptRoot
$python = $env:PYTHON
if (-not $python) { $python = "python" }

& $python "$root/scripts/aas_cli.py" @Args
exit $LASTEXITCODE
