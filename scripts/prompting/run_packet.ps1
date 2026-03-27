param(
    [Parameter(Mandatory=$true)]
    [string]$PacketJson
)

# Run the builder
python scripts/prompting/build_prompt_packet.py $PacketJson

if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to build prompt packet."
    exit 1
}

# Find the location of the generated packet
# We could parse the output of the script, but for now we'll rely on the structure
$dateStr = Get-Date -Format "yyyy-MM-dd"
$packetId = (Get-Content $PacketJson | ConvertFrom-Json).packet_id
$packetDir = "docs/planning/prompting/packs/$dateStr/$packetId"

Write-Host "`n--- Execution Command ---" -ForegroundColor Green
Write-Host "Get-Content `"$packetDir/gemini_prompt.md`" -Raw | gemini"
Write-Host "------------------------`n"
