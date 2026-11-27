. (Join-Path $PSScriptRoot 'scripts\Demo.Common.ps1')
$environmentSnapshot = Save-DemoProcessEnvironment
try {
    if (-not (Test-Path -LiteralPath $script:DemoStatePath)) { Write-Host 'Demo process state was not found; nothing was stopped.'; exit 0 }
    $stateFile = Join-Path $script:DemoStatePath 'processes.json'
    if (-not (Test-Path -LiteralPath $stateFile)) { throw "Process state is incomplete. Inspect processes manually; no arbitrary process was stopped. State: $script:DemoStatePath" }
    $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    foreach ($kind in @('frontend', 'backend')) {
        $entry = $state.$kind
        if ($null -eq $entry) { continue }
        $managedProperty = $entry.PSObject.Properties['managed']
        if ($managedProperty -and -not [bool]$entry.managed) {
            Write-Host "Leaving reused EFM-FIR $kind process PID $($entry.pid) running."
            continue
        }
        $process = Get-Process -Id ([int]$entry.pid) -ErrorAction SilentlyContinue
        if (-not $process) { Write-Host "Process $($entry.pid) is already stopped."; continue }
        $actual = $process.Path
        if (-not $actual -or [IO.Path]::GetFullPath($actual) -ne [IO.Path]::GetFullPath([string]$entry.path)) {
            throw "Refusing to stop PID $($entry.pid): executable does not match the process started by this demo script."
        }
        $port = if ($entry.port) { [int]$entry.port } elseif ($kind -eq 'backend') { 8000 } else { 5173 }
        $commandLine = Get-DemoProcessCommandLine -ProcessId ([int]$entry.pid)
        if (-not (Test-DemoProcessCommandLine -Kind $kind -Port $port -CommandLine $commandLine)) {
            throw "Refusing to stop PID $($entry.pid): command identity does not match the recorded EFM-FIR $kind listener."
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
} finally {
    Restore-DemoProcessEnvironment $environmentSnapshot
}
