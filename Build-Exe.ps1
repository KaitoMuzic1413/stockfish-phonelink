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
if (Test-Path $engine) { $addData += @("--add-data", "$engine;engine/stockfish") }
foreach ($f in @("windows_ocr.ps1","reference_opening.png","reference_checkmate.png")) {
  $p = Join-Path $root $f
  if (Test-Path $p) { $addData += @("--add-data", "$p;.") }
}

& ".venv\Scripts\python.exe" -m PyInstaller --noconsole --onefile --name StockfishPhoneLink @addData app.py
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

Write-Host "Done. Output: $root\dist\StockfishPhoneLink.exe"
