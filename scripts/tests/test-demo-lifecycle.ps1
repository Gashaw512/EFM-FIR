$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$statePath = Join-Path $repoRoot '.demo-state'
$common = Join-Path $repoRoot 'scripts\Demo.Common.ps1'
. $common
Import-DemoEnvironment

if (Test-Path -LiteralPath $statePath) {
    throw 'Refusing lifecycle test because .demo-state already exists; preserve the active demo state.'
}

$powershell = (Get-Command powershell.exe -ErrorAction Stop).Source
$startScript = Join-Path $repoRoot 'start-demo.ps1'
$stopScript = Join-Path $repoRoot 'stop-demo.ps1'
$testLogPath = Join-Path $env:TEMP ("efm-demo-lifecycle-{0}" -f $PID)
New-Item -ItemType Directory -Path $testLogPath -Force | Out-Null
$passed = 0

try {
    # Duplicate start must refuse existing state before it probes or starts any process.
    New-Item -ItemType Directory -Path $statePath | Out-Null
    '{}' | Set-Content -LiteralPath (Join-Path $statePath 'processes.json') -Encoding ascii
    $startOut = Join-Path $testLogPath 'duplicate-start.out.log'
    $startErr = Join-Path $testLogPath 'duplicate-start.err.log'
    $duplicate = Start-Process -FilePath $powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f $startScript),'-NoBrowser') -PassThru -Wait -RedirectStandardOutput $startOut -RedirectStandardError $startErr
    $duplicateOutput = (Get-Content $startOut -Raw -ErrorAction SilentlyContinue) + (Get-Content $startErr -Raw -ErrorAction SilentlyContinue)
    if ($duplicate.ExitCode -eq 0 -or $duplicateOutput -notmatch 'process state already exists') {
        throw 'Duplicate-start prevention did not refuse the existing state.'
    }
    if (-not (Test-Path -LiteralPath $statePath)) { throw 'Duplicate-start check modified the existing state.' }
    Remove-Item -LiteralPath $statePath -Recurse -Force
    $passed++; Write-Host 'PASS duplicate-start prevention leaves existing state untouched.'

    # A reused backend is explicitly unmanaged; shutdown must preserve its PID.
    $backendListeners = @(Get-DemoTcpListeners -Port 8000)
    if (-not $backendListeners.Count) { throw 'Lifecycle test requires an existing local port-8000 listener.' }
    $backendProcess = Get-Process -Id $backendListeners[0].PID -ErrorAction Stop
    $state = @{
        backend = @{ pid = $backendProcess.Id; path = $backendProcess.Path; managed = $false; port = 8000; kind = 'backend' }
        frontend = $null
    }
    New-Item -ItemType Directory -Path $statePath | Out-Null
    $state | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $statePath 'processes.json') -Encoding ascii
    $stopOut = Join-Path $testLogPath 'reused-stop.out.log'
    $stopErr = Join-Path $testLogPath 'reused-stop.err.log'
    $stopResult = Start-Process -FilePath $powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f $stopScript)) -PassThru -Wait -RedirectStandardOutput $stopOut -RedirectStandardError $stopErr
    if ($stopResult.ExitCode -ne 0) {
        $detail = Get-Content $stopErr -Raw -ErrorAction SilentlyContinue
        throw "Shutdown failed for a state containing a reused backend: $detail"
    }
    if (-not (Get-Process -Id $backendProcess.Id -ErrorAction SilentlyContinue)) {
        throw 'Shutdown terminated a backend recorded as reused/unmanaged.'
    }
    $passed++; Write-Host 'PASS shutdown leaves the reused backend running.'

    # A process with the right executable but a nonmatching command/bind is not owned.
    $frontendListeners = @(Get-DemoTcpListeners -Port 5173)
    if ($frontendListeners.Count) {
        $frontendProcess = Get-Process -Id $frontendListeners[0].PID -ErrorAction Stop
        $state = @{
            backend = $null
            frontend = @{ pid = $frontendProcess.Id; path = $frontendProcess.Path; managed = $true; port = 5173; kind = 'frontend' }
        }
        New-Item -ItemType Directory -Path $statePath | Out-Null
        $state | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $statePath 'processes.json') -Encoding ascii
        $stopOut = Join-Path $testLogPath 'unverified-stop.out.log'
        $stopErr = Join-Path $testLogPath 'unverified-stop.err.log'
        $stopResult = Start-Process -FilePath $powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f $stopScript)) -PassThru -Wait -RedirectStandardOutput $stopOut -RedirectStandardError $stopErr
        if ($stopResult.ExitCode -eq 0) { throw 'Shutdown accepted a process not proven to be the managed loopback Vite process.' }
        if (-not (Get-Process -Id $frontendProcess.Id -ErrorAction SilentlyContinue)) {
            throw 'Shutdown terminated a process whose command identity did not match.'
        }
        Remove-Item -LiteralPath $statePath -Recurse -Force
        $passed++; Write-Host 'PASS shutdown refuses an unverified frontend process and leaves it running.'
    } else {
        Write-Host 'INFO no port-5173 listener; unverified-frontend shutdown case was not applicable.'
    }

    Write-Host "Demo lifecycle checks passed: $passed. No database connection or schema operation was performed by this test script."
} finally {
    # The only state directory removed here is one this test created. No process is stopped in cleanup.
    if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath -Recurse -Force }
    if (Test-Path -LiteralPath $testLogPath) { Remove-Item -LiteralPath $testLogPath -Recurse -Force }
}
