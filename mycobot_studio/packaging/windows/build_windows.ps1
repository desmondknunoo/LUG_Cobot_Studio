<#
Build the Windows packages of myCobot Studio.

    powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1 [-Python "py -3.13"] [-SkipInstaller] [-SkipTests]

Steps: (1) icons, (2) unit tests, (3) PyInstaller one-folder build -> dist\myCobotStudio,
(4) self-test of the built exe with the simulated arm (never opens a COM port),
(5) portable zip -> dist\myCobotStudio-<ver>-windows-x64-portable.zip,
(6) Inno Setup installer -> dist\myCobotStudio-<ver>-windows-x64-setup.exe (if ISCC.exe is found).
Inno Setup: winget install JRSoftware.InnoSetup --scope user   (or https://jrsoftware.org/isdl.php)
#>
param(
    [string]$Python = "",
    [switch]$SkipInstaller,
    [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root

if (-not $Python) { $Python = if (Get-Command py.exe -ErrorAction SilentlyContinue) { "py -3.13" } else { "python" } }
$pyParts = @($Python.Split(" ", [StringSplitOptions]::RemoveEmptyEntries))
# Resolve the interpreter as an executable so it can never be confused with a PowerShell function or alias.
$pyExe = (Get-Command $pyParts[0] -CommandType Application | Select-Object -First 1).Source
$pyArgs = @($pyParts | Select-Object -Skip 1)
function Invoke-BuildPython {
    & $pyExe @pyArgs @args
    if ($LASTEXITCODE) { throw "python $($args -join ' ') failed ($LASTEXITCODE)" }
}
Set-Alias Py Invoke-BuildPython

$version = (& $pyExe @pyArgs -c "import mycobot_studio; print(mycobot_studio.__version__)").Trim()
Write-Host "== myCobot Studio $version (Windows build)"

Py packaging\icons\make_icons.py
if (-not $SkipTests) { Py -m pytest -q }

Py -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging\pyinstaller\mycobot_studio.spec

$exe = Join-Path $Root "dist\myCobotStudio\myCobotStudio.exe"
Write-Host "== self-test of $exe"
& $exe --self-test
if ($LASTEXITCODE) { throw "self-test of the built exe failed" }

$zip = Join-Path $Root "dist\myCobotStudio-$version-windows-x64-portable.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "dist\myCobotStudio" -DestinationPath $zip -CompressionLevel Optimal
Write-Host "== portable zip: $zip"

if (-not $SkipInstaller) {
    $iscc = @(
        (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source,
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $iscc) {
        Write-Warning "Inno Setup (ISCC.exe) not found: only the portable zip was built."
    } else {
        & $iscc "/DAppVersion=$version" "/DSourceDir=$Root\dist\myCobotStudio" "packaging\windows\mycobot_studio_installer.iss"
        if ($LASTEXITCODE) { throw "Inno Setup failed" }
        Write-Host "== installer: dist\myCobotStudio-$version-windows-x64-setup.exe"
    }
}
