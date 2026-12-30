param([Parameter(Mandatory=$true)][string]$Root,[Parameter(Mandatory=$true)][ValidateSet('kitten','omnivoice','oron','vits','mms')][string]$Engine,[ValidateSet('cpu','cuda')][string]$Device='cpu')
$ErrorActionPreference='Stop'
$runtime=Join-Path $Root 'python312'
$python=Join-Path $runtime 'python.exe'
New-Item -ItemType Directory -Force $Root | Out-Null
if (!(Test-Path $python)) {
 $installer=Join-Path $PSScriptRoot 'python-3.12.10-amd64.exe'
 $p=Start-Process -FilePath $installer -ArgumentList "/quiet InstallAllUsers=0 TargetDir=""$runtime"" Include_launcher=0 Include_test=0 Include_doc=0 PrependPath=0 Include_pip=1 AssociateFiles=0 Shortcuts=0" -Wait -PassThru
 if ($p.ExitCode -notin @(0,3010) -or !(Test-Path $python)) {throw "Python setup failed: $($p.ExitCode)"}
}
$env:PATH="$runtime;$runtime\Scripts;$env:PATH"
$env:PYTHONUTF8='1'
# A runtime can only have one torch backend at a time. Invalidate old markers before changes.
Get-ChildItem $Root -Filter "$Engine-*.ready" -ErrorAction SilentlyContinue | Remove-Item -Force
& "$PSScriptRoot\voice_lab\prepare.ps1" -Engine $Engine -Root $Root -Device $Device -NonCommercial
if (!$?) {throw 'Model preparation failed'}
Set-Content -Path (Join-Path $Root "$Engine-$Device.ready") -Value 'ready' -Encoding ascii
