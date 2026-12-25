param(
    [ValidateRange(1,65535)][int]$Port = 8019
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path $PSScriptRoot -Parent
$baseUrl = "http://127.0.0.1:$Port"
$listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
if ($listeners.Port -contains $Port) {
    throw "Port $Port is already in use. Check $baseUrl or pass -Port another free port."
}

$demoDir = Join-Path $env:TEMP ("nexus-controlled-ops-" + [guid]::NewGuid().ToString('N'))
$stdoutPath = Join-Path $demoDir 'nexus.stdout.log'
$stderrPath = Join-Path $demoDir 'nexus.stderr.log'
$nexusProcess = $null

Push-Location $repoRoot
try {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        uv --cache-dir (Join-Path $env:TEMP 'nexus-uv-cache') sync --locked
        if ($LASTEXITCODE) { throw 'Python environment setup failed.' }
    } elseif (-not (Test-Path '.venv\Scripts\python.exe')) {
        throw 'Install uv or create the documented .venv before starting the demo.'
    }

    $hasNode = (Get-Command node.exe -ErrorAction SilentlyContinue) -and (Get-Command npm.cmd -ErrorAction SilentlyContinue)
    if ($hasNode) {
        if ([version]((node -v).TrimStart('v')) -lt [version]'22.12.0') {
            throw 'Node.js 22.12+ or 24 is required.'
        }
        Push-Location frontend
        try {
            $stamp = 'node_modules/.nexus-lock'
            $hash = (Get-FileHash package-lock.json).Hash
            if (-not (Test-Path $stamp) -or (Get-Content $stamp) -ne $hash -or -not (Test-Path node_modules/.bin/vite.cmd)) {
                npm.cmd ci --ignore-scripts --no-fund --no-audit
                if ($LASTEXITCODE) { throw 'Frontend dependency setup failed.' }
                Set-Content $stamp $hash
            }
            npm.cmd run build
            if ($LASTEXITCODE) { throw 'Frontend build failed.' }
        } finally { Pop-Location }
    } elseif (-not (Test-Path 'frontend\dist\index.html')) {
        throw 'Node.js and npm are missing, and no production frontend build is present.'
    }

    & .\.venv\Scripts\python.exe examples\controlled_ops_demo.py --workdir $demoDir --mode prepare
    if ($LASTEXITCODE) { throw 'Controlled producer setup failed.' }

    $previous = @{}
    $demoEnvironment = @{
        INCIDENT_INTELLIGENCE_SOURCE_CATALOG_PATH = (Join-Path $demoDir 'catalog')
        INCIDENT_INTELLIGENCE_DATABASE_PATH = (Join-Path $demoDir 'nexus.sqlite')
        INCIDENT_INTELLIGENCE_REASONING_MODE = 'offline_deterministic'
        INCIDENT_INTELLIGENCE_MODEL_PROVIDER = 'mock'
        INCIDENT_INTELLIGENCE_MODEL_API_KEY = ''
    }
    foreach ($name in $demoEnvironment.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $demoEnvironment[$name], 'Process')
    }
    try {
        $nexusProcess = Start-Process -FilePath (Join-Path $repoRoot '.venv\Scripts\python.exe') `
            -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$Port") `
            -WorkingDirectory $repoRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath
    } finally {
        foreach ($name in $demoEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
        }
    }

    $deadline = (Get-Date).AddSeconds(45)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        if ($nexusProcess.HasExited) {
            throw "NEXUS exited during startup. See $stderrPath"
        }
        try {
            $health = Invoke-RestMethod -Uri "$baseUrl/health" -TimeoutSec 2
            if ($health.status -eq 'ok') { $ready = $true; break }
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }
    if (-not $ready) { throw "NEXUS did not become healthy. See $stderrPath" }

    & .\.venv\Scripts\python.exe examples\controlled_ops_demo.py --workdir $demoDir --mode investigate --nexus-url $baseUrl
    if ($LASTEXITCODE) { throw 'NEXUS did not verify the controlled incident.' }

    Write-Host "NEXUS is running at $baseUrl/ (PID $($nexusProcess.Id))."
    Write-Host "Controlled demo files: $demoDir"
    Write-Host 'Reasoning mode: offline deterministic; model calls: 0.'
    Write-Host "Server logs: $stdoutPath and $stderrPath"
} finally {
    Pop-Location
}
