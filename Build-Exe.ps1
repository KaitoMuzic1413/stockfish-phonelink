param(
  [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  & $Python bootstrap.py
  if ($LASTEXITCODE -ne 0) { throw "Setup failed" }
}

& $venvPython -c "import PyInstaller"
if ($LASTEXITCODE -ne 0) {
  & $venvPython -m pip install pyinstaller
  if ($LASTEXITCODE -ne 0) { throw "PyInstaller install failed" }
}

$addData = @()
$engine = Join-Path $root "engine\stockfish"
$engineExe = Join-Path $engine "stockfish-windows-x86-64-universal.exe"
if (-not (Test-Path $engineExe)) { throw "Missing Stockfish engine: $engineExe (run bootstrap.py first)" }
$addData += @("--add-data", "$engine;engine/stockfish")
foreach ($f in @("windows_ocr.ps1","reference_opening.png","reference_checkmate.png")) {
  $p = Join-Path $root $f
  if (-not (Test-Path $p)) { throw "Missing required resource: $p" }
  $addData += @("--add-data", "$p;.")
}

$package = Join-Path $root "PhoneLink-App"
$work = Join-Path $root "build\pyinstaller-release"
$buildWork = Join-Path $work "pyinstaller-work"
$specPath = Join-Path $work "pyinstaller-spec"
$bundle = Join-Path $work "StockfishPhoneLink"
New-Item -ItemType Directory -Force -Path $package, $buildWork, $specPath | Out-Null

& $venvPython -m PyInstaller --clean --noconfirm --noconsole --onedir `
  --name StockfishPhoneLink --distpath $work --workpath $buildWork --specpath $specPath `
  --collect-all customtkinter `
  @addData app.py
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

Copy-Item (Join-Path $bundle "*") $package -Recurse -Force
Copy-Item (Join-Path $root "README.md") $package -Force
foreach ($notice in @("Copying.txt", "AUTHORS")) {
  $source = Join-Path $engine $notice
  if (Test-Path $source) { Copy-Item $source $package -Force }
}
$legacyDist = Join-Path $root "dist"
$legacyExe = Join-Path $legacyDist "StockfishPhoneLink.exe"
$runningLegacy = Get-CimInstance Win32_Process | Where-Object {
  $_.ExecutablePath -eq $legacyExe
}
if ($runningLegacy) {
  Write-Warning "Skipped updating dist\StockfishPhoneLink.exe because it is currently running. Close it and rebuild to refresh the compatibility path."
} else {
  New-Item -ItemType Directory -Force -Path $legacyDist | Out-Null
  Copy-Item (Join-Path $package "StockfishPhoneLink.exe") $legacyDist -Force
  $legacyInternal = Join-Path $legacyDist "_internal"
  New-Item -ItemType Directory -Force -Path $legacyInternal | Out-Null
  Copy-Item (Join-Path $package "_internal\*") $legacyInternal -Recurse -Force
}

$archive = Join-Path $root "PhoneLink-App-win64.zip"
Compress-Archive -Path (Join-Path $package "*") -DestinationPath $archive -Force

Write-Host "Done. Open: $package\StockfishPhoneLink.exe"
if (-not $runningLegacy) { Write-Host "Updated compatibility path: $legacyExe" }
Write-Host "Download package: $archive"
