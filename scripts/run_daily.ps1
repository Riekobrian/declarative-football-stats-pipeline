param(
  [string]$ProjectRoot = "d:\MCP\REPOSTRUCTURE\epl-stats-pipeline",
  [string]$Snapshot = ""
)

$ErrorActionPreference = "Stop"

Set-Location $ProjectRoot

if (-not (Test-Path ".\fbref\Scripts\Activate.ps1")) {
  throw "Missing venv activation script at .\fbref\Scripts\Activate.ps1"
}

. .\fbref\Scripts\Activate.ps1

$timestamp = Get-Date -Format "yyyyMMddTHHmmssZ"
$historyDir = Join-Path $ProjectRoot "outputs\history"
if (-not (Test-Path $historyDir)) {
  New-Item -ItemType Directory -Path $historyDir | Out-Null
}

$logFile = Join-Path $historyDir "$timestamp-run.log"

Write-Host "[daily] Running epl-stats pipeline..."
Write-Host "[daily] Log file: $logFile"

#
# Native tools can emit stderr lines (warnings) even on successful exit codes.
# We evaluate success by $LASTEXITCODE after command completion.
$originalErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$hasNativeToggle = Get-Variable -Name PSNativeCommandUseErrorActionPreference -Scope Global -ErrorAction SilentlyContinue
if ($hasNativeToggle) {
  $originalNativePreference = $Global:PSNativeCommandUseErrorActionPreference
  $Global:PSNativeCommandUseErrorActionPreference = $false
}
if ([string]::IsNullOrWhiteSpace($Snapshot)) {
  & python -m runners.run_pipeline *>&1 | Tee-Object -FilePath $logFile
} else {
  & python -m runners.run_pipeline --snapshot $Snapshot *>&1 | Tee-Object -FilePath $logFile
}
if ($hasNativeToggle) {
  $Global:PSNativeCommandUseErrorActionPreference = $originalNativePreference
}
$ErrorActionPreference = $originalErrorActionPreference

if ($LASTEXITCODE -ne 0) {
  Write-Host "[daily] Pipeline failed (exit $LASTEXITCODE)." -ForegroundColor Red
  exit $LASTEXITCODE
}

Write-Host "[daily] Pipeline completed successfully." -ForegroundColor Green
Write-Host "[daily] Outputs:"
Write-Host "  outputs\pass_a.json"
Write-Host "  outputs\pass_b.json"
Write-Host "  outputs\epl_season.json"
Write-Host "  outputs\last_run.json"
