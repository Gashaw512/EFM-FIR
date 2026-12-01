Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:RepoRoot = Split-Path -Parent $PSScriptRoot
$script:DemoEnvPath = Join-Path $script:RepoRoot '.env.demo'
$script:DemoStatePath = Join-Path $script:RepoRoot '.demo-state'
$script:DemoRuntimeStatePath = Join-Path $env:LOCALAPPDATA 'EFM-FIR\demo-ai-runtime.json'
$script:DemoModel = 'qwen3.5:0.8b'

function Save-DemoProcessEnvironment {
    $names = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    @('APP_NAME','APP_ENV','DATABASE_URL','EFM_DEMO_MODE','JWT_SECRET','JWT_ALGORITHM','ACCESS_TOKEN_EXPIRE_MINUTES',
      'FIELD_ENCRYPTION_KEY','HMAC_LOOKUP_KEY','CORS_ORIGINS','INCIDENT_ID_PREFIX','INCIDENT_ID_SEQ_DIGITS','BUSINESS_TIMEZONE',
      'AI_ENABLED','AI_PROVIDER','AI_MODEL','AI_BASE_URL','AI_TIMEOUT','AI_MAX_OUTPUT_TOKENS',
      'AI_RUNTIME_STATE_PATH','EFM_DEMO_PYTHON') | ForEach-Object { [void]$names.Add($_) }
    if (Test-Path -LiteralPath $script:DemoEnvPath) {
        foreach ($line in Get-Content -LiteralPath $script:DemoEnvPath) {
            if ($line -match '^\s*#' -or $line -notmatch '=') { continue }
            $name = ($line -split '=', 2)[0].Trim()
            if ($name -match '^[A-Z][A-Z0-9_]*$') { [void]$names.Add($name) }
        }
    }
    $values = @{}
    foreach ($name in $names) { $values[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
    return $values
}

function Restore-DemoProcessEnvironment([hashtable]$Snapshot) {
    foreach ($name in $Snapshot.Keys) { [Environment]::SetEnvironmentVariable($name, $Snapshot[$name], 'Process') }
}

function Import-DemoEnvironment {
    if (-not (Test-Path -LiteralPath $script:DemoEnvPath)) {
        throw "Demo configuration is missing: $script:DemoEnvPath. Run .\setup-demo.ps1 first."
    }
    foreach ($line in Get-Content -LiteralPath $script:DemoEnvPath) {
        if ($line -match '^\s*#' -or $line -notmatch '=') { continue }
        $parts = $line -split '=', 2
        $name = $parts[0].Trim()
        $value = $parts[1]
        if ($name -notmatch '^[A-Z][A-Z0-9_]*$') { throw "Invalid setting name in .env.demo: $name" }
        [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
    if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is unavailable; cannot create a private AI runtime state location.' }
    $env:AI_RUNTIME_STATE_PATH = $script:DemoRuntimeStatePath
    if ($env:AI_MODEL) { $script:DemoModel = $env:AI_MODEL }
    if ($env:EFM_DEMO_MODE -ne 'true') { throw 'EFM_DEMO_MODE must be true for the local demo scripts.' }
    $backendPython = Join-Path $script:RepoRoot 'backend\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $backendPython)) { throw "Backend virtual environment is missing: $backendPython. Run .\setup-demo.ps1." }
    $env:EFM_DEMO_PYTHON = $backendPython
    $guard = @'
from app.core.config import get_settings, require_demo_database_scope
s=get_settings(); require_demo_database_scope(s)
print('Demo database guard passed for loopback database efm_fir_demo')
'@
    Push-Location (Join-Path $script:RepoRoot 'backend')
    try {
        $guard | & $backendPython - 2>&1 | Out-String | ForEach-Object { Write-Host $_.TrimEnd() }
        if ($LASTEXITCODE -ne 0) { throw 'The configured database is not the isolated local efm_fir_demo database.' }
    } finally { Pop-Location }
}

function Get-OllamaDiagnostics {
    $result = [ordered]@{ Installed = $false; Api = $false; Model = $false; ListenerPresent = $false; LoopbackOnly = $false; Detail = '' }
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollama) {
        $candidates = @(
            (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
            (Join-Path $env:ProgramFiles 'Ollama\ollama.exe')
        )
        $installedPath = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
        if ($installedPath) { $ollama = [pscustomobject]@{ Source = $installedPath } }
    }
    try { $listener = @(Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction Stop) } catch { $listener = @() }
    $addresses = @($listener | ForEach-Object { $_.LocalAddress })
    if (-not $addresses.Count) {
        # Some managed Windows environments block Get-NetTCPConnection; use
        # netstat as a read-only fallback rather than assuming loopback.
        try {
            $netstat = @(netstat.exe -ano -p tcp | Select-String '\s+LISTENING\s+\d+$' | ForEach-Object {
                $columns = (($_.Line.Trim()) -split '\s+')
                if ($columns.Count -ge 4 -and $columns[1] -match ':11434$') { $columns[1] }
            } | Where-Object { $_ })
            $addresses = @($netstat | ForEach-Object { $_ -replace ':11434$', '' -replace '^\[|\]$', '' })
        } catch { $addresses = @() }
    }
    $result.ListenerPresent = $addresses.Count -gt 0
    try {
        $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3
        $result.Api = $true
        $result.Model = @($tags.models | Where-Object { $_.name -eq $script:DemoModel }).Count -gt 0
    } catch { }
    # A functioning local API is sufficient to prove the runtime is active;
    # the CLI may be installed but omitted from this user's PATH.
    $result.Installed = [bool]$ollama -or $result.Api
    $result.LoopbackOnly = if ($addresses.Count -gt 0) { @($addresses | Where-Object { $_ -notin @('127.0.0.1', '::1') }).Count -eq 0 } else { -not $result.Api }
    $cli = if ($ollama) { 'available' } else { 'not on PATH/known install paths' }
    $result.Detail = "Ollama runtime=$($result.Installed); CLI=$cli; loopback API=$($result.Api); model $($script:DemoModel)=$($result.Model); listener present=$($result.ListenerPresent); loopback-only=$($result.LoopbackOnly)."
    return [pscustomobject]$result
}

function Get-DemoHardware {
    try {
        $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
        $totalGiB = [math]::Round([double]$os.TotalVisibleMemorySize / 1MB, 1)
        $availableGiB = [math]::Round([double]$os.FreePhysicalMemory / 1MB, 1)
        $gpuNames = @()
        try { $gpuNames = @(Get-CimInstance Win32_VideoController -ErrorAction Stop | ForEach-Object { $_.Name }) } catch { }
        return [pscustomobject]@{ Available = $true; TotalGiB = $totalGiB; AvailableGiB = $availableGiB; Gpu = ($gpuNames -join '; ') }
    } catch {
        return [pscustomobject]@{ Available = $false; TotalGiB = $null; AvailableGiB = $null; Gpu = 'Hardware inventory is not accessible to this process.' }
    }
}

function Get-DemoRuntimeSummary {
    $python = $env:EFM_DEMO_PYTHON
    $code = @'
import json
from sqlalchemy.engine import make_url
from app.core.config import get_settings
from app.services.local_ai import status
s=get_settings(); u=make_url(s.database_url); a=status(s)
print(json.dumps({"profile":"isolated synthetic demo", "database":u.database, "ai_requested":a["requested_enabled"], "ai_effective":a["effective_state"], "ai_message":a["message"]}))
'@
    Push-Location (Join-Path $script:RepoRoot 'backend')
    try {
        $output = $code | & $python - 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        return ($output | ConvertFrom-Json)
    } finally { Pop-Location }
}

function Get-DemoTcpListeners([int]$Port) {
    $listeners = [System.Collections.Generic.List[object]]::new()
    $netstatCommand = Get-Command netstat.exe -ErrorAction SilentlyContinue
    if (-not $netstatCommand) {
        try {
            return @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop | ForEach-Object {
                [pscustomobject]@{ Address = $_.LocalAddress; Port = $_.LocalPort; PID = $_.OwningProcess }
            })
        } catch { return @() }
    }
    $lines = @(& $netstatCommand.Source -ano -p tcp 2>$null)
    foreach ($line in $lines) {
        if ($line -notmatch '^\s*TCP\s+(?<local>\S+)\s+\S+\s+LISTENING\s+(?<pid>\d+)\s*$') { continue }
        $processId = [int]$Matches.pid
        $endpoint = $Matches.local
        if ($endpoint -match '^\[(?<address>.*)\]:(?<port>\d+)$') {
            $address = $Matches.address
            $localPort = [int]$Matches.port
        } elseif ($endpoint -match '^(?<address>.*):(?<port>\d+)$') {
            $address = $Matches.address
            $localPort = [int]$Matches.port
        } else { continue }
        if ($localPort -eq $Port) {
            $listeners.Add([pscustomobject]@{ Address = $address; Port = $localPort; PID = $processId })
        }
    }
    return @($listeners.ToArray())
}

function Get-DemoProcessCommandLine([int]$ProcessId) {
    try {
        $item = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
        return [string]$item.CommandLine
    } catch { return '' }
}

function Get-DemoBoundaryStatus([int]$Port) {
    try {
        $null = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/users" -TimeoutSec 3 -UseBasicParsing
        return 200
    } catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        return 0
    }
}

function Test-ExistingDemoBackend([int]$Port, [string]$ExpectedPython, [string]$ExpectedUvicorn) {
    $result = [ordered]@{ Found = $false; Reusable = $false; PID = 0; Path = ''; Reason = 'No listener is present.' }
    $listeners = @(Get-DemoTcpListeners -Port $Port)
    if ($listeners.Count -eq 0) { return [pscustomobject]$result }
    $result.Found = $true
    if ($listeners.Count -ne 1 -or $listeners[0].Address -ne '127.0.0.1') {
        $result.Reason = "Port $Port is occupied by a listener that is not exclusively bound to the loopback address 127.0.0.1. It will not be reused or stopped."
        return [pscustomobject]$result
    }
    $listener = $listeners[0]
    $result.PID = $listener.PID
    $process = Get-Process -Id $listener.PID -ErrorAction SilentlyContinue
    if (-not $process -or -not $process.Path) {
        $result.Reason = "Port $Port owner could not be identified safely; it will not be reused or stopped."
        return [pscustomobject]$result
    }
    $actualPath = [IO.Path]::GetFullPath($process.Path)
    $allowedPaths = @($ExpectedPython, $ExpectedUvicorn) | Where-Object { $_ } | ForEach-Object { [IO.Path]::GetFullPath($_) }
    if (-not @($allowedPaths | Where-Object { [string]::Equals($actualPath, $_, [StringComparison]::OrdinalIgnoreCase) }).Count) {
        $result.Reason = "Port $Port is not owned by the repository backend virtualenv executable; it will not be reused or stopped."
        return [pscustomobject]$result
    }
    $commandLine = Get-DemoProcessCommandLine -ProcessId $listener.PID
    if ($commandLine -notmatch '(?i)(?:-m\s+uvicorn|uvicorn(?:\.exe)?)' -or
        $commandLine -notmatch '(?i)app\.main:app' -or
        $commandLine -notmatch '(?i)--host\s+127\.0\.0\.1' -or
        $commandLine -notmatch "(?i)--port\s+$Port(?:\s|$)") {
        $result.Reason = "Port $Port owner does not match the expected loopback EFM-FIR Uvicorn command; it will not be reused or stopped."
        return [pscustomobject]$result
    }
    try {
        $spec = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/openapi.json" -TimeoutSec 3
        if ($spec.info.title -ne 'EFM-FIR API') { throw 'Unexpected API identity.' }
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 3
        if ($health.status -ne 'ok') { throw 'Liveness check failed.' }
        # The demo middleware blocks ordinary business APIs before auth. This
        # confirms the running app was started with EFM_DEMO_MODE=true; startup
        # validates that mode against the exact loopback efm_fir_demo URL.
        $demoProbeStatus = Get-DemoBoundaryStatus -Port $Port
        if ($demoProbeStatus -ne 403) { throw 'The synthetic-demo API boundary is not active.' }
        $dbHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health/db" -TimeoutSec 3
        if ($dbHealth.status -ne 'ok' -or $dbHealth.database -ne 'connected') { throw 'Database readiness check failed.' }
    } catch {
        $result.Reason = "Port $Port is not a healthy EFM-FIR synthetic-demo backend; it will not be reused or stopped."
        return [pscustomobject]$result
    }
    $result.Reusable = $true
    $result.Path = $actualPath
    $result.Reason = 'Healthy EFM-FIR synthetic-demo backend verified on loopback with the isolated demo guard active.'
    return [pscustomobject]$result
}

function Test-DemoProcessCommandLine([string]$Kind, [int]$Port, [string]$CommandLine) {
    if ([string]::IsNullOrWhiteSpace($CommandLine)) { return $false }
    if ($Kind -eq 'backend') {
        return $CommandLine -match '(?i)(?:-m\s+uvicorn|uvicorn(?:\.exe)?)' -and
            $CommandLine -match '(?i)app\.main:app' -and
            $CommandLine -match '(?i)--host\s+127\.0\.0\.1' -and
            $CommandLine -match "(?i)--port\s+$Port(?:\s|$)"
    }
    if ($Kind -eq 'frontend') {
        return $CommandLine -match '(?i)vite(?:\.js|\.mjs)' -and
            $CommandLine -match '(?i)--host\s+127\.0\.0\.1' -and
            $CommandLine -match "(?i)--port\s+$Port(?:\s|$)"
    }
    return $false
}

function Test-HttpEndpoint([string]$Uri, [string]$Label) {
    try {
        $response = Invoke-WebRequest -Uri $Uri -TimeoutSec 5 -UseBasicParsing
        Write-Host "PASS $Label (HTTP $($response.StatusCode))" -ForegroundColor Green
        return $true
    } catch {
        Write-Host "FAIL $Label : $($_.Exception.Message)" -ForegroundColor Red
        return $false
    }
}
