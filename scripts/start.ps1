param([ValidateRange(1,65535)][int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    foreach ($command in @('node','npm.cmd','uv')) {
        if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
            throw "Missing $command. Install Node.js 24 with npm and uv first."
        }
    }
    if ([version]((node -v).TrimStart('v')) -lt [version]'22.12.0') {
        throw 'Node.js 22.12+ or 24 is required.'
    }
    $base = "http://127.0.0.1:$Port"
    if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port -contains $Port) {
        throw "Port $Port is in use. Check $base or pass -Port 8001."
    }
    uv --cache-dir "$env:TEMP\codex-uv-cache" sync --locked
    if ($LASTEXITCODE) { throw 'Python environment setup failed. Check Python 3.11 or 3.12 and uv.' }
    Push-Location frontend
    try {
        $stamp = 'node_modules/.nexus-lock'
        $hash = (Get-FileHash package-lock.json).Hash
        if (-not (Test-Path $stamp) -or (Get-Content $stamp) -ne $hash -or -not (Test-Path node_modules/.bin/vite.cmd)) {
            npm.cmd ci --ignore-scripts --no-fund --no-audit
            if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' }
            Set-Content $stamp $hash
        }
        npm.cmd run build
        if ($LASTEXITCODE) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
    Write-Host "NEXUS   $base/"
    Write-Host "API     $base/docs"
    Write-Host 'Press Ctrl+C to stop.'
    & .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE) { throw 'Local server exited. Check the startup messages above.' }
} finally { Pop-Location }
