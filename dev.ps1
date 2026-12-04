param(
    [ValidateSet('all', 'frontend', 'backend')]
    [string]$Service = 'all',
    [switch]$AllowPaidModels,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$sourceThreadRoot = $PSScriptRoot
$originalPath = $env:PATH
Push-Location $sourceThreadRoot
try {
    if ($AllowPaidModels -and $Service -ne 'all') {
        throw '-AllowPaidModels applies only to the full application (-Service all).'
    }
    $webPackage = Get-Content -LiteralPath 'apps/web/package.json' -Raw | ConvertFrom-Json
    $backendManifest = Get-Content -LiteralPath 'apps/backend/pyproject.toml' -Raw
    $uvVersion = [regex]::Match($backendManifest, 'required-version\s*=\s*"==([^"]+)"').Groups[1].Value
    $toolRoot = Join-Path $env:LOCALAPPDATA 'SourceThread/tools'
    $toolDirectories = @(
        (Join-Path $toolRoot "node-v$($webPackage.engines.node)-win-x64"),
        (Join-Path $toolRoot "pnpm-$($webPackage.engines.pnpm)/node_modules/.bin"),
        (Join-Path $toolRoot "uv-$uvVersion")
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Container }
    $env:PATH = ($toolDirectories -join ';') + ';' + $env:PATH
    $requiredCommands = switch ($Service) {
        'frontend' { @('node', 'pnpm') }
        'backend' { @('uv') }
        'all' { @('uv', 'node', 'pnpm', 'docker') }
    }
    foreach ($command in $requiredCommands) {
        if (-not (Get-Command $command -ErrorAction SilentlyContinue)) { throw "Missing $command. Follow docs/development/local-development.md first." }
    }
    if ($Service -ne 'backend') {
        if ((node --version).Trim() -ne "v$($webPackage.engines.node)") { throw 'Node version does not match apps/web/package.json.' }
        if ((pnpm --version).Trim() -ne $webPackage.engines.pnpm) { throw 'pnpm version does not match apps/web/package.json.' }
    }
    if ($Service -ne 'frontend') {
        $actualUvVersion = [regex]::Match((uv --version).Trim(), '^uv ([0-9.]+)(?:\s|$)').Groups[1].Value
        if ($actualUvVersion -ne $uvVersion) { throw 'uv version does not match apps/backend/pyproject.toml.' }
    }
    if ($Service -eq 'all' -and -not $Check -and -not $AllowPaidModels) {
        throw 'Use .\dev.ps1 -AllowPaidModels to start all services. Workers can process queued jobs and incur Azure charges. Use -Check for configuration checks only.'
    }
    if ($Check -and $Service -ne 'all') {
        Write-Host "[dev] $Service tool versions checked; no dependencies installed or services started."
        return
    }
    if (-not $Check -and $Service -ne 'frontend') {
        uv sync --project apps/backend --locked
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependency synchronization failed.' }
    }
    if (-not $Check -and $Service -ne 'backend') {
        pnpm --dir apps/web install --frozen-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    }
    if ($Service -eq 'frontend') {
        Write-Host '[dev] Frontend only: http://localhost:3000. Ctrl+C stops it.'
        pnpm --dir apps/web dev
        if ($LASTEXITCODE -ne 0) { throw 'Frontend stopped with an error; see the output above.' }
        return
    }
    if ($Service -eq 'backend') {
        Write-Host '[dev] API only: http://127.0.0.1:8000/docs. Storage and workers are managed separately.'
        uv run --project apps/backend --locked uvicorn sourcethread.main:app --reload --reload-dir apps/backend/src --host 127.0.0.1 --port 8000 --loop asyncio:SelectorEventLoop --no-access-log
        if ($LASTEXITCODE -ne 0) { throw 'Backend stopped with an error; see the output above.' }
        return
    }
    $devArguments = @('run', '--project', 'apps/backend', '--locked', 'python', 'apps/backend/scripts/dev.py')
    if ($Check) { $devArguments += '--check' } else { $devArguments += '--allow-paid-models' }
    & uv @devArguments
    if ($LASTEXITCODE -ne 0) { throw 'Development launcher stopped. See the diagnostic above and .dev/logs.' }
} finally {
    $env:PATH = $originalPath
    Pop-Location
}
