. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')
$environmentSnapshot = Save-DemoProcessEnvironment
try {
    Import-DemoEnvironment
    if ($env:AI_ENABLED -ne 'true') { throw 'AI_ENABLED is not true in the local .env.demo. Run .\setup-demo.ps1 -EnableAI first.' }
    $ollamaCheck = Get-OllamaDiagnostics
    if (-not $ollamaCheck.Api -or -not $ollamaCheck.Model -or -not $ollamaCheck.LoopbackOnly) {
        throw "Live model preflight failed: $($ollamaCheck.Detail)"
    }
    Write-Host "Running one live synthetic FastAPI query using $script:DemoModel. No database connection is made." -ForegroundColor Cyan
    Push-Location (Join-Path $script:RepoRoot 'backend')
    try {
        & $env:EFM_DEMO_PYTHON -m scripts.verify_local_ai_demo
        if ($LASTEXITCODE -ne 0) { throw 'Live model/API verification failed. See the specific check results above.' }
    } finally { Pop-Location }
} catch {
    Write-Error $_
    exit 1
} finally {
    Restore-DemoProcessEnvironment $environmentSnapshot
}
