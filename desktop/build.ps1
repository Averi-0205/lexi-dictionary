$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { throw "Virtual environment not found." }
$dist = Join-Path $PSScriptRoot "dist"
$work = Join-Path $PSScriptRoot "build"
$source = Join-Path $PSScriptRoot "main.py"
$pyArgs = @("-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onefile", "--name", "Lexi", "--distpath", $dist, "--workpath", $work, "--specpath", $work, $source)
& $python @pyArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
Write-Host "Built: $(Join-Path $dist 'Lexi.exe')" -ForegroundColor Green