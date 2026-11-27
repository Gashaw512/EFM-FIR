param([switch]$EnableAI, [string]$Model = 'qwen3.5:0.8b')
. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')
$script:DemoModel = $Model
$environmentNames = @('DATABASE_URL','EFM_DEMO_MODE','JWT_SECRET','FIELD_ENCRYPTION_KEY','HMAC_LOOKUP_KEY',
    'AI_ENABLED','AI_PROVIDER','AI_MODEL','AI_BASE_URL','AI_TIMEOUT','AI_MAX_OUTPUT_TOKENS','EFM_DEMO_PYTHON')
$originalEnvironment = @{}
foreach ($name in $environmentNames) { $originalEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

try {
    if ($EnableAI) {
        $preflight = Get-OllamaDiagnostics
        if (-not $preflight.Installed -or -not $preflight.Api -or -not $preflight.Model -or -not $preflight.LoopbackOnly) {
            throw "Cannot enable actual AI; local Ollama/model preflight failed: $($preflight.Detail). Install Ollama and explicitly pull $script:DemoModel first."
        }
        $hardware = Get-DemoHardware
        if ($hardware.Available -and ($hardware.TotalGiB -lt 6 -or $hardware.AvailableGiB -lt 2)) {
            throw "Not enough memory for the configured small local model. Requires at least 6 GiB total and 2 GiB currently available; detected total=$($hardware.TotalGiB), available=$($hardware.AvailableGiB). $($hardware.Gpu)"
        }
        if (-not $hardware.Available) {
            Write-Warning "Could not inspect memory using Windows CIM. Ollama and the exact model are reachable, so setup will continue; verify RAM and run the inference check before presenting. $($hardware.Gpu)"
        }
    }
    $backend = Join-Path $script:RepoRoot 'backend'
    $frontend = Join-Path $script:RepoRoot 'frontend'
    $python = Get-Command python -ErrorAction SilentlyContinue
    $node = Get-Command node -ErrorAction SilentlyContinue
    $npm = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $python) { throw 'Python was not found. Install the repository-supported Python version, then reopen PowerShell.' }
    if (-not $node -or -not $npm) { throw 'Node.js/npm were not found. Install the repository-supported Node.js LTS, then reopen PowerShell.' }

    $venvPython = Join-Path $backend '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython)) {
        Write-Host 'Creating the project-local Python virtual environment...'
        & $python.Source -m venv (Join-Path $backend '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Python virtual environment creation failed.' }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $frontend 'node_modules'))) {
        Write-Host 'Installing locked frontend dependencies with npm ci...'
        Push-Location $frontend
        try { & $npm.Source ci; if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' } } finally { Pop-Location }
    }
    Write-Host 'Installing declared backend dependencies in backend\.venv...'
    & $venvPython -m pip install -r (Join-Path $backend 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }

    if (-not (Test-Path -LiteralPath $script:DemoEnvPath)) {
        Write-Host 'Create a fresh, empty PostgreSQL database named efm_fir_demo on this computer first.'
        Write-Host 'Do not use development, UAT, production, or any database containing records.'
        $secureUrl = Read-Host 'Enter the LOCAL demo DATABASE_URL (input hidden)' -AsSecureString
        $dbUrl = [System.Net.NetworkCredential]::new('', $secureUrl).Password
        if ($dbUrl -match '[\r\n]') { throw 'DATABASE_URL must be a single line.' }
        $env:EFM_DEMO_MODE = 'true'
        $env:DATABASE_URL = $dbUrl
        $guardCode = "from app.core.config import get_settings,require_demo_database_scope; s=get_settings(); require_demo_database_scope(s); from sqlalchemy import create_engine,inspect; i=inspect(create_engine(s.database_url)); t=i.get_table_names(schema='public'); print('Fresh demo database verified' if not t else 'Database is not empty'); raise SystemExit(0 if not t else 3)"
        Push-Location $backend
        try { & $venvPython -c $guardCode; if ($LASTEXITCODE -ne 0) { throw 'Refusing setup: the database must be empty and exactly efm_fir_demo on loopback.' } } finally { Pop-Location }

        $jwt = (& $venvPython -c 'import secrets; print(secrets.token_urlsafe(48))').Trim()
        $fernet = (& $venvPython -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())').Trim()
        $hmac = (& $venvPython -c 'import secrets; print(secrets.token_urlsafe(48))').Trim()
        $aiFlag = if ($EnableAI) { 'true' } else { 'false' }
        $lines = @(
            'APP_NAME=EFM-FIR', 'APP_ENV=development', 'EFM_DEMO_MODE=true',
            "DATABASE_URL=$dbUrl", "JWT_SECRET=$jwt", 'JWT_ALGORITHM=HS256', 'ACCESS_TOKEN_EXPIRE_MINUTES=120',
            "FIELD_ENCRYPTION_KEY=$fernet", "HMAC_LOOKUP_KEY=$hmac", 'CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173',
            "AI_ENABLED=$aiFlag", 'AI_PROVIDER=ollama', "AI_MODEL=$script:DemoModel", 'AI_BASE_URL=http://127.0.0.1:11434',
            'AI_TIMEOUT=45', 'AI_MAX_OUTPUT_TOKENS=500'
        )
        Set-Content -LiteralPath $script:DemoEnvPath -Value $lines -Encoding ascii
        $identity = "$env:USERDOMAIN\$env:USERNAME"
        & icacls.exe $script:DemoEnvPath /inheritance:r /grant:r "${identity}:(R,W)" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Could not restrict access to .env.demo; remove it securely and retry setup.' }
        $secureUrl = $null; $dbUrl = $null; $jwt = $null; $fernet = $null; $hmac = $null
    } elseif ($EnableAI) {
        Import-DemoEnvironment
        $script:DemoModel = $Model
        $env:AI_MODEL = $Model
        $ollamaCheck = Get-OllamaDiagnostics
        if (-not $ollamaCheck.Api -or -not $ollamaCheck.Model -or -not $ollamaCheck.LoopbackOnly) {
            throw "Cannot enable AI because preflight failed: $($ollamaCheck.Detail) Install/start Ollama and explicitly pull only $script:DemoModel, then rerun setup with -EnableAI."
        }
        $content = Get-Content -LiteralPath $script:DemoEnvPath -Raw
        $content = $content -replace '(?m)^AI_ENABLED=.*$', 'AI_ENABLED=true'
        $content = $content -replace '(?m)^AI_MODEL=.*$', "AI_MODEL=$script:DemoModel"
        Set-Content -LiteralPath $script:DemoEnvPath -Value $content -Encoding ascii
    }

    Import-DemoEnvironment
    Push-Location $backend
    try {
        Write-Host 'Applying the checked-in Alembic chain to the verified empty local demo database...'
        & $venvPython -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) { throw 'Demo database migration failed; see the migration output above. No other database was targeted.' }
        Write-Host 'Creating the fixed synthetic local demo users...'
        & $venvPython -m scripts.seed_intelligence_demo
        if ($LASTEXITCODE -ne 0) { throw 'Synthetic demo-user seeding failed; no user permissions were changed outside efm_fir_demo.' }
    } finally { Pop-Location }

    $ollamaCheck = Get-OllamaDiagnostics
    $hardware = Get-DemoHardware
    if ($hardware.Available) { Write-Host "Hardware preflight: RAM $($hardware.AvailableGiB) GiB free / $($hardware.TotalGiB) GiB total; GPU: $($hardware.Gpu)" }
    else { Write-Host "Hardware preflight unavailable: $($hardware.Gpu)" -ForegroundColor Yellow }
    if ($EnableAI -and (-not $ollamaCheck.Api -or -not $ollamaCheck.Model -or -not $ollamaCheck.LoopbackOnly)) {
        throw "Requested AI-enabled setup did not pass local model preflight: $($ollamaCheck.Detail)"
    }
    Write-Host ''
    Write-Host 'Demo setup completed. No AI model was installed or downloaded.' -ForegroundColor Green
    Write-Host "Ollama preflight: $($ollamaCheck.Detail)"
    if (-not $ollamaCheck.Model) { Write-Host "For an explicit model download, first install Ollama and run: ollama pull $script:DemoModel" -ForegroundColor Yellow }
    Write-Host 'Next: .\start-demo.ps1'
} catch {
    Write-Error $_
    exit 1
} finally {
    foreach ($name in $environmentNames) {
        $value = $originalEnvironment[$name]
        if ($null -eq $value) { [Environment]::SetEnvironmentVariable($name, $null, 'Process') }
        else { [Environment]::SetEnvironmentVariable($name, $value, 'Process') }
    }
}
