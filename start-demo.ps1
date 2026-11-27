param([switch]$NoBrowser)
. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')

try {
    $createdDemoState = $false
    Import-DemoEnvironment
    if (Test-Path -LiteralPath $script:DemoStatePath) { throw 'Demo appears to be running already. Use .\check-demo.ps1, or stop it with .\stop-demo.ps1 first.' }
    $ollamaCheck = Get-OllamaDiagnostics
    if ($env:AI_ENABLED -eq 'true' -and (-not $ollamaCheck.Installed -or -not $ollamaCheck.Api -or -not $ollamaCheck.Model -or -not $ollamaCheck.LoopbackOnly)) {
        throw "AI_ENABLED=true but the actual local model preflight failed: $($ollamaCheck.Detail). Disable AI in .env.demo for deterministic fallback, or install/start Ollama and explicitly pull $script:DemoModel."
    }
    if ($env:AI_ENABLED -eq 'true') {
        $hardware = Get-DemoHardware
        if ($hardware.Available -and ($hardware.TotalGiB -lt 6 -or $hardware.AvailableGiB -lt 2)) {
            throw "AI is enabled but available memory is below the small-model minimum (6 GiB total / 2 GiB free). $($hardware.Gpu)"
        }
        if (-not $hardware.Available) {
            Write-Warning "Could not inspect RAM using Windows CIM. Startup will continue because configured Ollama is reachable; confirm the actual question test before presenting. $($hardware.Gpu)"
        }
    }
    foreach ($port in @(8000, 5173)) {
        if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw "Port $port is already in use. Stop the conflicting local process before starting the demo." }
    }

    New-Item -ItemType Directory -Path $script:DemoStatePath -Force | Out-Null
    $createdDemoState = $true
    $backend = Join-Path $script:RepoRoot 'backend'
    $frontend = Join-Path $script:RepoRoot 'frontend'
    $python = $env:EFM_DEMO_PYTHON
    $node = (Get-Command node -ErrorAction Stop).Source
    $vite = Join-Path $frontend 'node_modules\vite\bin\vite.js'
    if (-not (Test-Path -LiteralPath $vite)) { throw 'Vite is missing. Run .\setup-demo.ps1 to install locked frontend dependencies.' }
    $backendOut = Join-Path $script:DemoStatePath 'backend.out.log'
    $backendErr = Join-Path $script:DemoStatePath 'backend.err.log'
    $frontendOut = Join-Path $script:DemoStatePath 'frontend.out.log'
    $frontendErr = Join-Path $script:DemoStatePath 'frontend.err.log'

    $api = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr
    Start-Sleep -Milliseconds 600
    if ($api.HasExited) { throw "Backend startup failed (exit $($api.ExitCode)). Inspect $backendErr; configuration secrets are not displayed by this script." }
    $viteArgs = '"{0}" --host 127.0.0.1 --port 5173 --strictPort' -f $vite
    $ui = Start-Process -FilePath $node -ArgumentList $viteArgs -WorkingDirectory $frontend -WindowStyle Hidden -PassThru -RedirectStandardOutput $frontendOut -RedirectStandardError $frontendErr
    Start-Sleep -Milliseconds 600
    if ($ui.HasExited) { Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue; Get-ChildItem -LiteralPath $script:DemoStatePath -File | Remove-Item -Force; Remove-Item -LiteralPath $script:DemoStatePath -Force; throw "Frontend startup failed (exit $($ui.ExitCode)). Inspect $frontendErr." }
    @{ backend = @{ pid = $api.Id; path = $python }; frontend = @{ pid = $ui.Id; path = $node } } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $script:DemoStatePath 'processes.json') -Encoding ascii

    $apiReady = $false; $uiReady = $false
    for ($i = 0; $i -lt 40; $i++) {
        if (-not $api.HasExited) { try { $null = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; $apiReady = $true } catch { } }
        if (-not $ui.HasExited) { try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:5173/login' -TimeoutSec 2 -UseBasicParsing; $uiReady = $true } catch { } }
        if ($apiReady -and $uiReady) { break }
        Start-Sleep -Milliseconds 750
    }
    if (-not $apiReady -or -not $uiReady) {
        if (-not $apiReady) { Write-Host "Backend did not become healthy. Log: $backendErr" -ForegroundColor Red }
        if (-not $uiReady) { Write-Host "Frontend did not become available. Log: $frontendErr" -ForegroundColor Red }
        & (Join-Path $PSScriptRoot 'stop-demo.ps1')
        throw 'Demo startup was incomplete; both processes were stopped.'
    }

    Write-Host 'EFM-FIR local synthetic demo is running.' -ForegroundColor Green
    Write-Host 'Frontend: http://127.0.0.1:5173/login'
    Write-Host 'Backend:  http://127.0.0.1:8000'
    if ($env:AI_ENABLED -eq 'true') { Write-Host "Local AI preflight passed: $($ollamaCheck.Detail)" -ForegroundColor Green }
    else { Write-Host 'AI is disabled; the interface will state that deterministic fallback is being used.' -ForegroundColor Yellow }
    if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173/login' }
} catch {
    if ($createdDemoState -and (Test-Path -LiteralPath $script:DemoStatePath) -and -not (Test-Path -LiteralPath (Join-Path $script:DemoStatePath 'processes.json'))) {
        Get-ChildItem -LiteralPath $script:DemoStatePath -File | Remove-Item -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $script:DemoStatePath -Force -ErrorAction SilentlyContinue
    }
    Write-Error $_
    exit 1
}
