$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
py -3.12 -m venv .venv
if ($LASTEXITCODE) { throw 'Python 3.12 x64 required' }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.lock
if ($LASTEXITCODE) { throw 'Failed to install Python packages' }
npm.cmd install --prefix tooling --no-audit --no-fund --ignore-scripts '@ffprobe-installer/win32-x64@5.1.0'
if ($LASTEXITCODE) { throw 'Failed to install ffprobe' }
$version = node.exe --version
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/nodejs/node/$version/LICENSE" -OutFile 'tooling/node-LICENSE.txt'
& $python build.py --zip
if ($LASTEXITCODE) { throw 'Build failed' }
