param([string]$PythonExe, [string]$PreviousTools)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ($PythonExe) {
    & $PythonExe -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32 or sys.prefix != sys.base_prefix)'
    if ($LASTEXITCODE) { throw 'Select a base Python 3.12 x64 interpreter' }
    & $PythonExe -m venv .venv
} else {
    py -3.12 -m venv .venv
}
if ($LASTEXITCODE) { throw 'Python 3.12 x64 required' }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.lock
if ($LASTEXITCODE) { throw 'Failed to install Python packages' }
npm.cmd install --prefix tooling --no-audit --no-fund --ignore-scripts '@ffprobe-installer/win32-x64@5.1.0'
if ($LASTEXITCODE) { throw 'Failed to install ffprobe' }
$version = node.exe --version
if ($PreviousTools) {
    $previousNode = Join-Path $PreviousTools 'node.exe'
    $license = Join-Path $PreviousTools 'node-LICENSE.txt'
    if ((Get-FileHash -LiteralPath $previousNode).Hash -ne (Get-FileHash -LiteralPath (Get-Command node.exe).Source).Hash) {
        throw 'Previous Node binary differs from current node.exe'
    }
    if ((Get-Item -LiteralPath $license).Length -lt 1) { throw 'Empty license' }
    Copy-Item -LiteralPath $license -Destination 'tooling/node-LICENSE.txt'
} else {
    Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/nodejs/node/$version/LICENSE" -OutFile 'tooling/node-LICENSE.txt'
}
& $python build.py --zip
if ($LASTEXITCODE) { throw 'Build failed' }
