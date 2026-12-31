param(
    [ValidateSet('All','OmniVoice','Khalkha','Kitten')][string]$Engine='All',
    [ValidateSet('CPU','CUDA')][string]$Device='CUDA',
    [string]$Python='python'
)
$ErrorActionPreference = 'Stop'
function Run([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed: $LASTEXITCODE" }
}
$tools = $PSScriptRoot
$models = [IO.Path]::GetFullPath((Join-Path $tools '..\..\models\mn-research'))
New-Item -ItemType Directory -Force $models | Out-Null
$index = if ($Device -eq 'CUDA') { 'https://download.pytorch.org/whl/cu128' } else { 'https://download.pytorch.org/whl/cpu' }
function Env([string]$Name) {
    $dir = Join-Path $tools $Name
    if (!(Test-Path "$dir\Scripts\python.exe")) { Run $Python @('-m','venv',$dir) }
    $exe = Join-Path $dir 'Scripts\python.exe'
    Run $exe @('-m','pip','install','--upgrade','pip')
    Run $exe @('-m','pip','install','torch==2.8.0','torchaudio==2.8.0','--index-url',$index)
    Run $exe @('-m','pip','install','huggingface_hub','soundfile','numpy')
    return $exe
}
function Download([string]$Exe,[string]$Id,[string]$Dir,[string]$Revision='main') {
    $code = 'import sys,json; from pathlib import Path; from huggingface_hub import HfApi,snapshot_download; repo,path,revision=sys.argv[1:]; sha=HfApi().model_info(repo,revision=revision).sha; snapshot_download(repo_id=repo,revision=sha,local_dir=path); Path(path,"rainydub-model.json").write_text(json.dumps({"repo":repo,"revision":sha}),encoding="utf-8")'
    Run $Exe @('-c',$code,$Id,$Dir,$Revision)
}
if ($Engine -in @('All','OmniVoice','Khalkha')) {
    $omni = Env 'omni-env'
    Run $omni @('-m','pip','install','omnivoice @ git+https://github.com/k2-fsa/OmniVoice.git@08be0b4ccbac3e13e374e86fbfead4b4cac343e2','peft','soundfile')
    Download $omni 'k2-fsa/OmniVoice' (Join-Path $models 'omnivoice') 'c5fdb5cc'
    if ($Engine -in @('All','Khalkha')) {
        Download $omni 'khanddorj/omnivoice-khalkha-lora' (Join-Path $models 'omnivoice-khalkha')
    }
    Run $omni @('-m','pip','check')
}
if ($Engine -in @('All','Kitten')) {
    $kitten = Env 'kitten-env'
    $teacher = Join-Path $models 'kitten-teacher'
    $style = Join-Path $models 'StyleTTS2'
    Download $kitten 'sergei10a/mongolian-tts-voice-clone-kitten-teacher' $teacher
    if (!(Test-Path "$style\.git")) { Run 'git' @('clone','https://github.com/yl4579/StyleTTS2.git',$style) }
    Run $kitten @('-m','pip','install','-r',"$teacher\code\requirements.txt")
    Run $kitten @('-m','pip','check')
}
Write-Host 'Research model setup complete. Restart RainyDUB and select a voice engine. Model licenses: CC BY-NC. Use authorized voices only.'
