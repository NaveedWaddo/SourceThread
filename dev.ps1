param(
    [switch]$AllowPaidModels,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$sourceThreadRoot = $PSScriptRoot
$originalPath = $env:PATH
Push-Location $sourceThreadRoot
try {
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
    foreach ($command in @('uv', 'node', 'pnpm', 'docker')) {
        if (-not (Get-Command $command -ErrorAction SilentlyContinue)) { throw "Missing $command. Follow docs/development/local-development.md first." }
    }
    if ((node --version).Trim() -ne "v$($webPackage.engines.node)") { throw 'Node version does not match apps/web/package.json.' }
    if ((pnpm --version).Trim() -ne $webPackage.engines.pnpm) { throw 'pnpm version does not match apps/web/package.json.' }
    $actualUvVersion = [regex]::Match((uv --version).Trim(), '^uv ([0-9.]+)(?:\s|$)').Groups[1].Value
    if ($actualUvVersion -ne $uvVersion) { throw 'uv version does not match apps/backend/pyproject.toml.' }
    if (-not $Check -and -not $AllowPaidModels) {
        throw 'Use .\dev.ps1 -AllowPaidModels to start all services. Workers can process queued jobs and incur Azure charges. Use -Check for configuration checks only.'
    }
    if (-not $Check) {
        uv sync --project apps/backend --locked
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependency synchronization failed.' }
        pnpm --dir apps/web install --frozen-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    }
    $devArguments = @('run', '--project', 'apps/backend', '--locked', 'python', 'apps/backend/scripts/dev.py')
    if ($Check) { $devArguments += '--check' } else { $devArguments += '--allow-paid-models' }
    & uv @devArguments
    if ($LASTEXITCODE -ne 0) { throw 'Development launcher stopped. See the diagnostic above and .dev/logs.' }
} finally {
    $env:PATH = $originalPath
    Pop-Location
}
