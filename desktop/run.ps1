$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$source = Join-Path $PSScriptRoot "main.py"
if (-not (Test-Path -LiteralPath $python)) { throw "Virtual environment not found." }
Start-Process -FilePath $python -ArgumentList @($source) -WindowStyle Hidden