. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')
$environmentSnapshot = Save-DemoProcessEnvironment
try {
    Import-DemoEnvironment
    $failed = $false
    $backendDir = Join-Path $script:RepoRoot 'backend'
    $dbCheck = @'
from sqlalchemy import create_engine,text
from app.core.config import get_settings,validate_demo_database_scope
s=get_settings(); validate_demo_database_scope(s)
with create_engine(s.database_url,connect_args={"connect_timeout":3}).connect() as c: c.execute(text("select 1"))
print("PASS isolated demo PostgreSQL connection; no records queried")
'@
    Push-Location $backendDir
    try {
        $dbCheck | & $env:EFM_DEMO_PYTHON - 2>&1 | ForEach-Object { Write-Host $_ }
        if ($LASTEXITCODE -ne 0) { Write-Host 'FAIL database: unavailable or did not pass the efm_fir_demo loopback guard.' -ForegroundColor Red; $failed = $true }
    } finally { Pop-Location }

    if (-not (Test-HttpEndpoint 'http://127.0.0.1:8000/api/health' 'Backend health')) { $failed = $true }
    try {
        Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/intelligence-demo/analytics' -TimeoutSec 5 -UseBasicParsing | Out-Null
        Write-Host 'FAIL anonymous protected API request was not denied.' -ForegroundColor Red; $failed = $true
    } catch {
        $status = [int]$_.Exception.Response.StatusCode
        if ($status -eq 401) { Write-Host 'PASS anonymous Intelligence API request denied (HTTP 401).' -ForegroundColor Green }
        else { Write-Host "FAIL anonymous protected API request returned HTTP $status (expected 401)." -ForegroundColor Red; $failed = $true }
    }
    if (-not (Test-HttpEndpoint 'http://127.0.0.1:5173/login' 'Frontend login route')) { $failed = $true }

    $ollamaCheck = Get-OllamaDiagnostics
    $hardware = Get-DemoHardware
    if ($hardware.Available) { Write-Host "Hardware: $($hardware.AvailableGiB) GiB free / $($hardware.TotalGiB) GiB total; GPU: $($hardware.Gpu)" }
    else { Write-Host "Hardware inventory unavailable: $($hardware.Gpu)" -ForegroundColor Yellow }
    if ($ollamaCheck.Installed) {
        Write-Host $ollamaCheck.Detail
        if (-not $ollamaCheck.LoopbackOnly) { Write-Host 'FAIL Ollama listener is not confirmed loopback-only.' -ForegroundColor Red; $failed = $true }
    } else { Write-Host 'INFO Ollama not installed; local AI is unavailable. Deterministic mode remains available.' -ForegroundColor Yellow }
    $summary = Get-DemoRuntimeSummary
    if ($summary) { Write-Host "AI requested=$($summary.ai_requested); effective=$($summary.ai_effective): $($summary.ai_message)" }
    else { Write-Host 'WARN AI runtime status could not be read; application health checks remain independent.' -ForegroundColor Yellow }
    if ($failed) { throw 'One or more local demo checks failed. Review the specific diagnostic above.' }
    Write-Host 'All required local demo checks passed.' -ForegroundColor Green
} catch {
    Write-Error $_
    exit 1
} finally {
    Restore-DemoProcessEnvironment $environmentSnapshot
}
