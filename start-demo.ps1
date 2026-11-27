param([switch]$NoBrowser)
. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')

try {
    $createdDemoState = $false
    Import-DemoEnvironment
    if (Test-Path -LiteralPath $script:DemoStatePath) {
        throw 'Demo process state already exists. Use .\check-demo.ps1, or stop only the processes recorded by .\stop-demo.ps1 first.'
    }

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

    $backend = Join-Path $script:RepoRoot 'backend'
    $frontend = Join-Path $script:RepoRoot 'frontend'
    $python = [IO.Path]::GetFullPath($env:EFM_DEMO_PYTHON)
    $uvicorn = [IO.Path]::GetFullPath((Join-Path $backend '.venv\Scripts\uvicorn.exe'))
    $node = (Get-Command node -ErrorAction Stop).Source
    $vite = Join-Path $frontend 'node_modules\vite\bin\vite.js'
    if (-not (Test-Path -LiteralPath $vite)) { throw 'Vite is missing. Run .\setup-demo.ps1 to install locked frontend dependencies.' }

    $backendReuse = Test-ExistingDemoBackend -Port 8000 -ExpectedPython $python -ExpectedUvicorn $uvicorn
    if ($backendReuse.Found -and -not $backendReuse.Reusable) { throw $backendReuse.Reason }
    $frontendListeners = @(Get-DemoTcpListeners -Port 5173)
    if ($frontendListeners.Count) {
        $addresses = ($frontendListeners | ForEach-Object { $_.Address }) -join ', '
        throw "Port 5173 is already occupied ($addresses). The existing frontend is not managed or reused by this script; identify it before freeing the port. No process was stopped."
    }

    New-Item -ItemType Directory -Path $script:DemoStatePath -Force | Out-Null
    $createdDemoState = $true
    $backendOut = Join-Path $script:DemoStatePath 'backend.out.log'
    $backendErr = Join-Path $script:DemoStatePath 'backend.err.log'
    $frontendOut = Join-Path $script:DemoStatePath 'frontend.out.log'
    $frontendErr = Join-Path $script:DemoStatePath 'frontend.err.log'

    $backendManaged = -not $backendReuse.Reusable
    if ($backendManaged) {
        $api = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr
        $backendPid = $api.Id
        $backendPath = $python
    } else {
        $backendPid = $backendReuse.PID
        $backendPath = $backendReuse.Path
        Write-Host 'Reusing the healthy EFM-FIR backend. It is verified as the project virtualenv Uvicorn process, loopback-only, database-ready and guarded to the synthetic demo database.' -ForegroundColor Green
    }

    $stateFile = Join-Path $script:DemoStatePath 'processes.json'
    @{ backend = @{ pid = $backendPid; path = $backendPath; managed = $backendManaged; port = 8000; kind = 'backend' }; frontend = $null } |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $stateFile -Encoding ascii

    if ($backendManaged) {
        Start-Sleep -Milliseconds 600
        if ($api.HasExited) { throw "Backend startup failed (exit $($api.ExitCode)). Inspect $backendErr; configuration secrets are not displayed by this script." }
    }
    $viteArgs = '"{0}" --host 127.0.0.1 --port 5173 --strictPort' -f $vite
    $ui = Start-Process -FilePath $node -ArgumentList $viteArgs -WorkingDirectory $frontend -WindowStyle Hidden -PassThru -RedirectStandardOutput $frontendOut -RedirectStandardError $frontendErr
    @{ backend = @{ pid = $backendPid; path = $backendPath; managed = $backendManaged; port = 8000; kind = 'backend' }; frontend = @{ pid = $ui.Id; path = $node; managed = $true; port = 5173; kind = 'frontend' } } |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $stateFile -Encoding ascii
    Start-Sleep -Milliseconds 600
    if ($ui.HasExited) { throw "Frontend startup failed (exit $($ui.ExitCode)). Inspect $frontendErr." }

    $apiReady = $false; $uiReady = $false
    for ($i = 0; $i -lt 40; $i++) {
        if (Get-Process -Id $backendPid -ErrorAction SilentlyContinue) {
            try {
                $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
                $dbHealth = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health/db' -TimeoutSec 2
                $apiReady = $health.status -eq 'ok' -and $dbHealth.status -eq 'ok' -and $dbHealth.database -eq 'connected'
            } catch { }
        }
        if (-not $ui.HasExited) { try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:5173/login' -TimeoutSec 2 -UseBasicParsing; $uiReady = $true } catch { } }
        if ($apiReady -and $uiReady) { break }
        Start-Sleep -Milliseconds 750
    }
    if (-not $apiReady -or -not $uiReady) {
        if (-not $apiReady) { Write-Host "Backend did not become healthy. Log: $backendErr" -ForegroundColor Red }
        if (-not $uiReady) { Write-Host "Frontend did not become available. Log: $frontendErr" -ForegroundColor Red }
        & (Join-Path $PSScriptRoot 'stop-demo.ps1')
        throw 'Demo startup was incomplete; only processes started by this run were stopped. A reused backend was left running.'
    }

    Write-Host 'EFM-FIR local synthetic demo is running.' -ForegroundColor Green
    Write-Host 'Frontend: http://127.0.0.1:5173/login'
    Write-Host 'Backend:  http://127.0.0.1:8000'
    if ($env:AI_ENABLED -eq 'true') { Write-Host "Local AI preflight passed: $($ollamaCheck.Detail)" -ForegroundColor Green }
    else { Write-Host 'AI is disabled; the interface will state that deterministic fallback is being used.' -ForegroundColor Yellow }
    if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173/login' }
} catch {
    if ($createdDemoState -and (Test-Path -LiteralPath $script:DemoStatePath)) {
        $stateFile = Join-Path $script:DemoStatePath 'processes.json'
        if (Test-Path -LiteralPath $stateFile) {
            & (Join-Path $PSScriptRoot 'stop-demo.ps1')
        } else {
            Get-ChildItem -LiteralPath $script:DemoStatePath -File | Remove-Item -Force -ErrorAction SilentlyContinue
            Remove-Item -LiteralPath $script:DemoStatePath -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Error $_
    exit 1
}
