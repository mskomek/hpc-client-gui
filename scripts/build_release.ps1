param(
    [Parameter(Mandatory = $true)]
    [string]$Version,
    [switch]$Offline,
    [string]$LinuxImage = "hpc-client-gui-linux-build:24.04"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker is required for the Linux release build."
}

$cacheRoot = Join-Path $Root ".cache/release"
foreach ($path in @("pip", "appimagetool")) {
    New-Item -ItemType Directory -Force (Join-Path $cacheRoot $path) | Out-Null
}

$image = docker images -q $LinuxImage
if (-not $image) {
    if ($Offline) { throw "Linux build image '$LinuxImage' is not cached." }
    $previousErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        docker build -t $LinuxImage -f build/linux/Dockerfile .
        $imageBuildExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($imageBuildExitCode -ne 0) { throw "Linux build image build failed with exit code $imageBuildExitCode." }
}

$offlineValue = if ($Offline) { "1" } else { "0" }
$linuxCommand = @'
set -eu
if [ ! -x /cache/appimagetool/appimagetool-x86_64.AppImage ]; then
  if [ "$RELEASE_OFFLINE" = "1" ]; then echo "AppImage tool is not cached" >&2; exit 2; fi
  wget --tries=6 --retry-connrefused --waitretry=5 --timeout=30 \
    -O /cache/appimagetool/appimagetool-x86_64.AppImage \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x /cache/appimagetool/appimagetool-x86_64.AppImage
fi
if [ ! -x /cache/venv/bin/python ]; then python3 -m venv /cache/venv; fi
/cache/venv/bin/pip install -r requirements-release.lock
/cache/venv/bin/pip install -e . --no-deps
/cache/venv/bin/pyinstaller -y --clean build/linux/hpc-client-gui-linux.spec
cd /tmp
/cache/appimagetool/appimagetool-x86_64.AppImage --appimage-extract >/dev/null
cd /work
export APPIMAGETOOL=/tmp/squashfs-root/AppRun
/cache/venv/bin/python scripts/release_linux.py --version "$RELEASE_VERSION" --execute
'@
$lf = [string][char]10
$linuxCommand = $linuxCommand -replace '\r?\n', $lf

$linuxScriptDirectory = Join-Path $Root ".tmp"
New-Item -ItemType Directory -Force $linuxScriptDirectory | Out-Null
$linuxScriptName = "release-build-$Version-$PID.sh"
$linuxScriptPath = Join-Path $linuxScriptDirectory $linuxScriptName
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($linuxScriptPath, $linuxCommand, $utf8NoBom)

$linuxDockerArguments = @(
    "run",
    "--rm",
    "--privileged",
    "-e", "RELEASE_VERSION=$Version",
    "-e", "RELEASE_OFFLINE=$offlineValue",
    "-v", ($Root + ":/work"),
    "-v", ($cacheRoot + "/pip:/root/.cache/pip"),
    "-v", ($cacheRoot + ":/cache"),
    "-w", "/work",
    $LinuxImage,
    "bash", "/work/.tmp/$linuxScriptName"
)
$linuxPreviousErrorActionPreference = $ErrorActionPreference
$linuxExitCode = 1
try {
    $ErrorActionPreference = "Continue"
    & docker @linuxDockerArguments 2>&1
    $linuxExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $linuxPreviousErrorActionPreference
    if (Test-Path -LiteralPath $linuxScriptPath) {
        [System.IO.File]::Delete($linuxScriptPath)
    }
}
if ($linuxExitCode -ne 0) { throw "Linux release build failed with exit code $linuxExitCode." }

$vcxsrvPreviousErrorActionPreference = $ErrorActionPreference
$vcxsrvArguments = @("-NoProfile", "-File", "scripts/fetch_vcxsrv.ps1")
if ($Offline) { $vcxsrvArguments += "-Offline" }
try {
    $ErrorActionPreference = "Continue"
    powershell @vcxsrvArguments 2>&1
    $vcxsrvExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $vcxsrvPreviousErrorActionPreference
}
if ($vcxsrvExitCode -ne 0) { throw "VcXsrv fetch failed with exit code $vcxsrvExitCode." }
if (-not (Test-Path -LiteralPath (Join-Path $Root "third_party/vcxsrv/vcxsrv.exe") -PathType Leaf)) {
    throw "VcXsrv bundle missing after fetch: third_party/vcxsrv/vcxsrv.exe not found."
}

$plinkPreviousErrorActionPreference = $ErrorActionPreference
$plinkArguments = @("-NoProfile", "-File", "scripts/fetch_plink.ps1")
if ($Offline) { $plinkArguments += "-Offline" }
try {
    $ErrorActionPreference = "Continue"
    powershell @plinkArguments 2>&1
    $plinkExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $plinkPreviousErrorActionPreference
}
if ($plinkExitCode -ne 0) { throw "PuTTY plink fetch failed with exit code $plinkExitCode." }

$previousHpcRequireVcxsrv = $env:HPC_REQUIRE_VCXSRV
$previousHpcRequirePlink = $env:HPC_REQUIRE_PLINK
$env:HPC_REQUIRE_VCXSRV = "1"
$env:HPC_REQUIRE_PLINK = "1"
$guiPreviousErrorActionPreference = $ErrorActionPreference
try {
    $ErrorActionPreference = "Continue"
    pyinstaller -y --clean build/windows/hpc-client-gui.spec 2>&1
    $guiPyInstallerExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $guiPreviousErrorActionPreference
    if ($null -eq $previousHpcRequireVcxsrv) {
        Remove-Item Env:HPC_REQUIRE_VCXSRV -ErrorAction SilentlyContinue
    }
    else {
        $env:HPC_REQUIRE_VCXSRV = $previousHpcRequireVcxsrv
    }
    if ($null -eq $previousHpcRequirePlink) {
        Remove-Item Env:HPC_REQUIRE_PLINK -ErrorAction SilentlyContinue
    }
    else {
        $env:HPC_REQUIRE_PLINK = $previousHpcRequirePlink
    }
}
if ($guiPyInstallerExitCode -ne 0) { throw "Windows GUI build failed with exit code $guiPyInstallerExitCode." }
python scripts/wx_package_content.py --bundle-dir dist/hpc-client-gui --output build/audit/w16-package-content-windows.json
if ($LASTEXITCODE -ne 0) { throw "Windows GUI package-content gate failed." }
$cliPreviousErrorActionPreference = $ErrorActionPreference
try {
    $ErrorActionPreference = "Continue"
    pyinstaller -y --clean build/windows/hpc-client-cli.spec 2>&1
    $cliPyInstallerExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $cliPreviousErrorActionPreference
}
if ($cliPyInstallerExitCode -ne 0) { throw "Windows CLI build failed with exit code $cliPyInstallerExitCode." }
$packagePreviousErrorActionPreference = $ErrorActionPreference
try {
    $ErrorActionPreference = "Continue"
    powershell -NoProfile -File scripts/package_release.ps1 -Version $Version 2>&1
    $packageExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $packagePreviousErrorActionPreference
}
if ($packageExitCode -ne 0) { throw "Windows release packaging failed with exit code $packageExitCode." }

Write-Host "Release complete: dist/releases/v$Version"
