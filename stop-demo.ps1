. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')
try {
    if (-not (Test-Path -LiteralPath $script:DemoStatePath)) { Write-Host 'Demo process state was not found; nothing was stopped.'; exit 0 }
    $stateFile = Join-Path $script:DemoStatePath 'processes.json'
    if (-not (Test-Path -LiteralPath $stateFile)) { throw "Process state is incomplete. Inspect processes manually; no arbitrary process was stopped. State: $script:DemoStatePath" }
    $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    foreach ($entry in @($state.frontend, $state.backend)) {
        $process = Get-Process -Id ([int]$entry.pid) -ErrorAction SilentlyContinue
        if (-not $process) { Write-Host "Process $($entry.pid) is already stopped."; continue }
        $actual = $process.Path
        if (-not $actual -or [IO.Path]::GetFullPath($actual) -ne [IO.Path]::GetFullPath([string]$entry.path)) {
            throw "Refusing to stop PID $($entry.pid): executable does not match the process started by this demo script."
        }
        Stop-Process -Id $process.Id -ErrorAction Stop
        Write-Host "Stopped demo process PID $($entry.pid)."
    }
    Get-ChildItem -LiteralPath $script:DemoStatePath -File | Remove-Item -Force
    Remove-Item -LiteralPath $script:DemoStatePath -Force
    Write-Host 'Demo stopped. The isolated demo database and synthetic data were preserved.' -ForegroundColor Green
} catch {
    Write-Error $_
    exit 1
}
