param([Parameter(Mandatory=$true)][string]$Root,[Parameter(Mandatory=$true)][ValidateSet('kitten','omnivoice','oron','vits','mms')][string]$Engine,[ValidateSet('cpu','cuda')][string]$Device='cpu')
$ErrorActionPreference='Stop'
$runtime=Join-Path $PSScriptRoot 'python312'
$python=Join-Path $runtime 'python.exe'
New-Item -ItemType Directory -Force $Root | Out-Null
if(!(Test-Path $python)){throw 'Missing bundled Python. Reinstall RainyDUB.'}
$env:RAINYDUB_PYTHON=$python
$env:PATH="$runtime;$runtime\Scripts;$env:PATH"
$env:PYTHONUTF8='1'
# A runtime can only have one torch backend at a time. Invalidate old markers before changes.
Get-ChildItem $Root -Filter "$Engine-*.ready" -ErrorAction SilentlyContinue | Remove-Item -Force
& "$PSScriptRoot\voice_lab\prepare.ps1" -Engine $Engine -Root $Root -Device $Device -NonCommercial
if (!$?) {throw 'Model preparation failed'}
Set-Content -Path (Join-Path $Root "$Engine-$Device.ready") -Value 'ready' -Encoding ascii
