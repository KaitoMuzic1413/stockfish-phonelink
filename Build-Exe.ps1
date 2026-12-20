param(
  [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  & $Python bootstrap.py
  if ($LASTEXITCODE -ne 0) { throw "Setup failed" }
}

& ".venv\Scripts\python.exe" -m pip install --upgrade pyinstaller
if ($LASTEXITCODE -ne 0) { throw "PyInstaller install failed" }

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

& ".venv\Scripts\python.exe" -m PyInstaller --noconsole --onefile --name StockfishPhoneLink @addData app.py
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

Write-Host "Done. Output: $root\dist\StockfishPhoneLink.exe"
