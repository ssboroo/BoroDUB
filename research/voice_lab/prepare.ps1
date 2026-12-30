param(
 [Parameter(Mandatory=$true)][ValidateSet("kitten","omnivoice")][string]$Engine,
 [Parameter(Mandatory=$true)][string]$Root,
 [ValidateSet("cpu","cuda")][string]$Device = "cpu",
 [switch]$NonCommercial
)
$ErrorActionPreference = 'Stop'
if (!$NonCommercial) { throw "Voice Lab is for noncommercial research only." }
$Root = [System.IO.Path]::GetFullPath($Root)
New-Item -ItemType Directory -Force $Root | Out-Null
$venv = Join-Path $Root "venv-$Engine"
function Checked([string]$command,[string[]]$arguments) {
 & $command @arguments
 if ($LASTEXITCODE -ne 0) { throw "$command failed with $LASTEXITCODE" }
}
Checked python @('-m','venv',$venv)
$py=Join-Path $venv 'Scripts/python.exe'
if ($Engine -eq 'kitten') {
 Checked $py @('-m','pip','install','onnxruntime==1.32.0','librosa==1.0.1','soundfile==0.14.0','huggingface_hub==0.36.0')
} else {
 $index = if ($Device -eq 'cuda') {'https://download.pytorch.org/whl/cu128'} else {'https://download.pytorch.org/whl/cpu'}
 Checked $py @('-m','pip','install','torch==2.8.0','torchaudio==2.8.0','--index-url',$index)
 Checked $py @('-m','pip','install','omnivoice==0.2.1','soundfile')
}
Checked $py @("$PSScriptRoot/prepare.py",'--engine',$Engine,'--root',$Root,'--noncommercial')
Write-Host "Research runtime prepared: $Root"
