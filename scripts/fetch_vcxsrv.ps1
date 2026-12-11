# scripts/fetch_vcxsrv.ps1
#
# Fetch the pinned VcXsrv installer, verify it, and extract the bundle used
# by the Windows package (see src/hpc_gui/services/embedded_xserver_launch.py).
#
# Windows PowerShell 5.1 compatible. This runs at build time (called by
# scripts/build_release.ps1); nothing is downloaded at application runtime.
#
# Every run verifies the installer (size + SHA256) and extracts a fresh copy:
# no run skips work because files already exist. The verified
# installer is cached at <CacheDir>/vcxsrv-64.21.1.16.1.installer.exe; a later
# run re-verifies the cache (no download when it is valid). With -Offline the
# script never downloads: a missing or invalid cache is an error naming the
# expected cache path.
param(
    [string]$CacheDir = ".cache/vcxsrv",
    [string]$Destination = "third_party/vcxsrv",
    [string]$SevenZip = "",
    [string]$InstallerPath = "",
    [switch]$Offline
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

# --- Pinned upstream (verified; do not change) ---
$VcxsrvVersion = "21.1.16.1"
$VcxsrvUrl = "https://github.com/marchaesen/vcxsrv/releases/download/21.1.16.1/vcxsrv-64.21.1.16.1.installer.exe"
$VcxsrvSize = 42993397
$VcxsrvSha256 = "DF7FED8F49665D0592528AB6BE9D07111EA73C6848283D128B77690E05B8F90B"
$VcxsrvSourceUrl = "https://github.com/marchaesen/vcxsrv"
$VcxsrvSourceTag = "21.1.16.1"
$VcxsrvSourceForgeUrl = "https://sourceforge.net/projects/vcxsrv/"

function Test-VcXsrvInstallerFile {
    param([string]$Path)
    $actualSize = (Get-Item -LiteralPath $Path).Length
    if ($actualSize -ne $VcxsrvSize) {
        throw "VcXsrv installer size mismatch: expected $VcxsrvSize bytes, got $actualSize bytes (file: $Path)."
    }
    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash
    if ($actualHash -ne $VcxsrvSha256) {
        throw "VcXsrv installer SHA256 mismatch: expected $VcxsrvSha256, got $actualHash (file: $Path)."
    }
}

# TLS 1.2 is required by GitHub on hosts whose .NET default is older.
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072

$Root = Split-Path -Parent $PSScriptRoot
if (-not [System.IO.Path]::IsPathRooted($CacheDir)) {
    $CacheDir = Join-Path $Root $CacheDir
}
if (-not [System.IO.Path]::IsPathRooted($Destination)) {
    $Destination = Join-Path $Root $Destination
}

$cachedInstallerName = "vcxsrv-64.21.1.16.1.installer.exe"
$cachedInstaller = Join-Path $CacheDir $cachedInstallerName
$downloadTemp = "$cachedInstaller.download"

New-Item -ItemType Directory -Force $CacheDir | Out-Null

# Delete partial downloads left by interrupted runs.
Get-ChildItem -LiteralPath $CacheDir -Filter "*.download" -Force -ErrorAction SilentlyContinue |
    Remove-Item -Force -ErrorAction SilentlyContinue

$installerFile = ""
if (-not [string]::IsNullOrWhiteSpace($InstallerPath)) {
    if (-not (Test-Path -LiteralPath $InstallerPath -PathType Leaf)) {
        throw "VcXsrv installer not found: $InstallerPath"
    }
    $installerFile = $InstallerPath
    Test-VcXsrvInstallerFile -Path $installerFile
}
else {
    $useCached = $false
    if (Test-Path -LiteralPath $cachedInstaller -PathType Leaf) {
        try {
            Test-VcXsrvInstallerFile -Path $cachedInstaller
            $useCached = $true
            Write-Host "VcXsrv $VcxsrvVersion cache valid; reusing $cachedInstaller."
        }
        catch {
            if ($Offline) {
                throw "VcXsrv cached installer is invalid: $cachedInstaller. Re-run without -Offline to download it again. ($($_.Exception.Message))"
            }
            Write-Host "VcXsrv cached installer is invalid; deleting and downloading again."
            Remove-Item -LiteralPath $cachedInstaller -Force -ErrorAction SilentlyContinue
            $useCached = $false
        }
    }
    if (-not $useCached) {
        if ($Offline) {
            throw "VcXsrv installer is not cached: $cachedInstaller. Re-run without -Offline to download it."
        }
        Write-Host "Downloading VcXsrv $VcxsrvVersion from $VcxsrvUrl ..."
        $downloaded = $false
        for ($attempt = 1; $attempt -le 3; $attempt++) {
            try {
                Invoke-WebRequest -UseBasicParsing -Uri $VcxsrvUrl -OutFile $downloadTemp -TimeoutSec 60
                $downloaded = $true
                break
            }
            catch {
                if ($attempt -eq 3) {
                    throw "VcXsrv download failed after 3 attempts: $($_.Exception.Message)"
                }
                Start-Sleep -Seconds 5
            }
        }
        if (-not $downloaded) {
            throw "VcXsrv download failed after 3 attempts."
        }
        try {
            Test-VcXsrvInstallerFile -Path $downloadTemp
        }
        catch {
            Remove-Item -LiteralPath $downloadTemp -Force -ErrorAction SilentlyContinue
            throw
        }
        Move-Item -LiteralPath $downloadTemp -Destination $cachedInstaller -Force
        $installerFile = $cachedInstaller
    }
    else {
        $installerFile = $cachedInstaller
    }
}

if ([string]::IsNullOrWhiteSpace($SevenZip)) {
    $onPath = Get-Command 7z.exe -ErrorAction SilentlyContinue
    if ($onPath) {
        $SevenZip = $onPath.Source
    }
    else {
        $candidate = Join-Path $env:ProgramFiles "7-Zip\7z.exe"
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $SevenZip = $candidate
        }
    }
}
if ([string]::IsNullOrWhiteSpace($SevenZip) -or -not (Test-Path -LiteralPath $SevenZip -PathType Leaf)) {
    throw "7-Zip (7z.exe) not found. Install it with 'winget install --id 7zip.7zip' or pass -SevenZip <path to 7z.exe>."
}

$destinationParent = Split-Path -Parent $Destination
$staging = Join-Path $destinationParent ("vcxsrv.staging-" + $PID)
$backup = Join-Path $destinationParent ("vcxsrv.backup-" + $PID)
try {
    # Sweep stale staging/backup directories from concurrent or killed builds.
    Get-ChildItem -LiteralPath $destinationParent -Filter "vcxsrv.staging-*" -Force -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath $destinationParent -Filter "vcxsrv.backup-*" -Force -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $staging | Out-Null

    # Extract (only reached after successful verification above).
    $previousErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $SevenZip x $installerFile ("-o" + $staging) -y 2>&1
        $sevenZipExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($sevenZipExitCode -ne 0) {
        throw "7-Zip extraction failed with exit code $sevenZipExitCode."
    }

    $pruneNames = @('$PLUGINSDIR', 'uninstall.exe', 'plink.exe', 'xlaunch.exe', 'xcalc.exe', 'xclock.exe', 'libxml2-2.dll', 'libiconv-2.dll', 'libgcc_s_sjlj-1.dll', 'libwinpthread-1.dll')
    foreach ($name in $pruneNames) {
        $target = Join-Path $staging $name
        if (Test-Path -LiteralPath $target) {
            Remove-Item -LiteralPath $target -Recurse -Force
        }
    }
    foreach ($pattern in @('XCalc*', 'XClock*')) {
        Get-ChildItem -LiteralPath $staging -Filter $pattern -Force -ErrorAction SilentlyContinue |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    }

    $versionLines = @(
        "VcXsrv $VcxsrvVersion",
        "URL: $VcxsrvUrl",
        "SHA256: $VcxsrvSha256",
        "Source: $VcxsrvSourceUrl (tag $VcxsrvSourceTag)",
        "SourceForge: $VcxsrvSourceForgeUrl",
        "Contents: unmodified upstream binaries (a subset: the installer, uninstaller and unused tools are removed)"
    )
    Set-Content -LiteralPath (Join-Path $staging "VCXSRV_VERSION.txt") -Value $versionLines -Encoding Ascii

    if (Test-Path -LiteralPath $Destination) {
        try {
            Move-Item -LiteralPath $Destination -Destination $backup -Force -ErrorAction Stop
        }
        catch {
            throw "VcXsrv destination is locked ($Destination). Close the app or VcXsrv and retry. ($($_.Exception.Message))"
        }
    }
    try {
        Move-Item -LiteralPath $staging -Destination $Destination -ErrorAction Stop
    }
    catch {
        if (Test-Path -LiteralPath $backup) {
            Move-Item -LiteralPath $backup -Destination $Destination -Force -ErrorAction SilentlyContinue
        }
        throw
    }
    if (Test-Path -LiteralPath $backup) {
        Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction SilentlyContinue
    }
}
catch {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue
    }
    throw
}

Write-Host "VcXsrv $VcxsrvVersion staged at $Destination."
exit 0
