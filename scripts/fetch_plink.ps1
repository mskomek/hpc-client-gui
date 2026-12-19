param(
    [string]$CacheDir = ".cache/putty",
    [string]$Destination = "third_party/putty",
    [switch]$Offline
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Version = "0.85"
$Url = "https://the.earth.li/~sgtatham/putty/0.85/w64/plink.exe"
$Size = 1036448
$Sha256 = "969f36879d5716aa1a9811f43a6a6510e8f08372dbeb9695b810b9c776f39c75"

$Root = Split-Path -Parent $PSScriptRoot
if (-not [System.IO.Path]::IsPathRooted($CacheDir)) { $CacheDir = Join-Path $Root $CacheDir }
if (-not [System.IO.Path]::IsPathRooted($Destination)) { $Destination = Join-Path $Root $Destination }
$cached = Join-Path $CacheDir "plink-$Version.exe"
$temporary = "$cached.download"
$output = Join-Path $Destination "plink.exe"

function Test-Plink([string]$Path) {
    $actualSize = (Get-Item -LiteralPath $Path).Length
    if ($actualSize -ne $Size) { throw "PuTTY plink.exe size mismatch: expected $Size bytes, got $actualSize ($Path)." }
    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
    if ($actualHash -ne $Sha256) { throw "PuTTY plink.exe SHA-256 mismatch: expected $Sha256, got $actualHash ($Path)." }
}

New-Item -ItemType Directory -Force $CacheDir | Out-Null
if (Test-Path -LiteralPath $cached -PathType Leaf) {
    try { Test-Plink $cached }
    catch {
        if ($Offline) { throw "Cached PuTTY plink.exe is invalid: $cached. Re-run without -Offline. $($_.Exception.Message)" }
        Remove-Item -LiteralPath $cached -Force
    }
}
if (-not (Test-Path -LiteralPath $cached -PathType Leaf)) {
    if ($Offline) { throw "PuTTY plink.exe is not cached. Expected verified cache file: $cached" }
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
    try { Invoke-WebRequest -Uri $Url -OutFile $temporary -UseBasicParsing -TimeoutSec 60 }
    catch { Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue; throw "Failed to download PuTTY $Version plink.exe from $Url. $($_.Exception.Message)" }
    try { Test-Plink $temporary; Move-Item -LiteralPath $temporary -Destination $cached -Force }
    catch { Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue; throw }
}
Test-Plink $cached
New-Item -ItemType Directory -Force $Destination | Out-Null
Copy-Item -LiteralPath $cached -Destination $output -Force
Test-Plink $output
Write-Host "Verified PuTTY $Version plink.exe: $output"
