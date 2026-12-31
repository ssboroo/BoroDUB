param(
 [Parameter(Mandatory=$true)][ValidateSet("kitten","omnivoice","oron","vits","mms")][string]$Engine,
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
$runtime=if($env:RAINYDUB_PYTHON){$env:RAINYDUB_PYTHON}else{'python'}
Checked $runtime @('-I','-m','venv',$venv)
$py=Join-Path $venv 'Scripts/python.exe'
if ($Engine -eq 'kitten') {
 Checked $py @('-m','pip','install','onnxruntime==1.32.0','librosa==1.0.1','soundfile==0.14.0','huggingface_hub==0.36.0')
} else {
 $index = if ($Device -eq 'cuda') {'https://download.pytorch.org/whl/cu128'} else {'https://download.pytorch.org/whl/cpu'}
 Checked $py @('-m','pip','install','torch==2.8.0','torchaudio==2.8.0','--index-url',$index)
 switch ($Engine) {
  'omnivoice' { Checked $py @('-m','pip','install','omnivoice==0.2.1','soundfile') }
  'oron' { Checked $py @('-m','pip','install','f5-tts==1.2.1','soundfile','https://github.com/btseee/oron-tts/archive/494c3940518cf2246fec5833b45da1a78acd7f03.zip') }
  'vits' { Checked $py @('-m','pip','install','coqui-tts==0.29.0','soundfile','https://github.com/btseee/oron-tts/archive/494c3940518cf2246fec5833b45da1a78acd7f03.zip') }
  'mms' { Checked $py @('-m','pip','install','transformers==4.57.6','soundfile','https://github.com/btseee/oron-tts/archive/494c3940518cf2246fec5833b45da1a78acd7f03.zip') }
 }
}
Checked $py @("$PSScriptRoot/prepare.py",'--engine',$Engine,'--root',$Root,'--noncommercial')
if ($Engine -ne 'kitten') {
 Checked $py @('-c',"import torch; assert '$Device' != 'cuda' or torch.cuda.is_available(), 'CUDA unavailable. Select CPU.'")
}
Write-Host "Research runtime prepared: $Root"
