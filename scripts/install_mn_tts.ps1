param(
    [ValidateSet('All','OmniVoice','Khalkha','Kitten')][string]$Engine='All',
    [ValidateSet('CPU','CUDA')][string]$Device='CUDA',
    [string]$Python='python',
    [string]$ModelsRoot='',
    [switch]$Bootstrap
)
$ErrorActionPreference = 'Stop'
function Run([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed: $LASTEXITCODE" }
}
$tools = $PSScriptRoot
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$env:PYTHONUTF8 = '1'
$env:PYTHONUNBUFFERED = '1'
function Find-Python311 {
    $paths = @("$env:LOCALAPPDATA\Programs\Python\Python311\python.exe", "$env:ProgramFiles\Python311\python.exe")
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        $found = & $launcher.Source -3.11 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $found) { $paths += "$found" }
    }
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike '*\WindowsApps\*') { $paths += $cmd.Source }
    foreach ($p in $paths) {
        if ((Test-Path $p) -and (& $p -c 'import sys; print(int(sys.version_info[:2]==(3,11) and sys.maxsize>2**32))' 2>$null) -eq '1') { return $p }
    }
    return $null
}
function Install-Prerequisite([string]$Id) {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (!$winget) { throw "Windows App Installer (winget) is required to install $Id. Install it or the prerequisite manually." }
    Write-Host "Installing prerequisite: $Id"
    Run $winget.Source @('install','--id',$Id,'--exact','--source','winget','--scope','user','--accept-package-agreements','--accept-source-agreements','--disable-interactivity','--silent')
}
if ($Bootstrap) {
    $existing = Find-Python311
    if (!$existing) { Install-Prerequisite 'Python.Python.3.11'; $existing = Find-Python311 }
    if (!$existing) { throw '64-bit Python 3.11 was not found after installation.' }
    $Python = $existing
    $gitDirs = @("$env:LOCALAPPDATA\Programs\Git\cmd", "$env:ProgramFiles\Git\cmd")
    foreach ($dir in $gitDirs) {
        if (Test-Path "$dir\git.exe") { $env:PATH = "$dir;$env:PATH"; break }
    }
    if (!(Get-Command git.exe -ErrorAction SilentlyContinue)) {
        Install-Prerequisite 'Git.Git'
        foreach ($dir in $gitDirs) {
            if (Test-Path "$dir\git.exe") { $env:PATH = "$dir;$env:PATH"; break }
        }
    }
    if (!(Get-Command git.exe -ErrorAction SilentlyContinue)) { throw 'Git could not be located after installation.' }
}
$models = if ($ModelsRoot) { Join-Path $ModelsRoot 'mn-research' } else { [IO.Path]::GetFullPath((Join-Path $tools '..\..\models\mn-research')) }
New-Item -ItemType Directory -Force $models | Out-Null
$index = if ($Device -eq 'CUDA') { 'https://download.pytorch.org/whl/cu128' } else { 'https://download.pytorch.org/whl/cpu' }
function Env([string]$Name) {
    $dir = Join-Path $tools $Name
    if (!(Test-Path "$dir\Scripts\python.exe")) { Run $Python @('-m','venv',$dir) }
    $exe = Join-Path $dir 'Scripts\python.exe'
    Run $exe @('-m','pip','install','--upgrade','pip')
    Write-Host "Installing PyTorch ($Device)"
    $wantCuda = if ($Device -eq 'CUDA') { '1' } else { '0' }
    $currentCuda = & $exe -c 'import importlib.util; s=importlib.util.find_spec("torch"); print(-1 if s is None else int(__import__("torch").version.cuda is not None))' 2>$null
    $argsTorch = @('-m','pip','install','torch==2.8.0','torchaudio==2.8.0','--index-url',$index)
    if ($LASTEXITCODE -eq 0 -and "$currentCuda" -match '^[01]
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
    Set-Content (Join-Path $tools 'omni-env/rainydub-device.txt') $Device -Encoding ascii
}
if ($Engine -in @('All','Kitten')) {
    $kitten = Env 'kitten-env'
    $teacher = Join-Path $models 'kitten-teacher'
    $style = Join-Path $models 'StyleTTS2'
    Download $kitten 'sergei10a/mongolian-tts-voice-clone-kitten-teacher' $teacher
    if (!(Test-Path "$style\.git")) { Run 'git' @('clone','https://github.com/yl4579/StyleTTS2.git',$style) }
    Run $kitten @('-m','pip','install','-r',"$teacher\code\requirements.txt")
    Run $kitten @('-m','pip','check')
    Set-Content (Join-Path $tools 'kitten-env/rainydub-device.txt') $Device -Encoding ascii
}
Write-Host 'Research model setup complete. Restart RainyDUB and select a voice engine. Model licenses: CC BY-NC. Use authorized voices only.'
 -and "$currentCuda" -ne $wantCuda) { $argsTorch += '--force-reinstall' }
    Run $exe $argsTorch
    Run $exe @('-c','import torch,sys; assert (torch.version.cuda is not None)==(sys.argv[1]=="CUDA"), "Wrong PyTorch build"; assert sys.argv[1]!="CUDA" or torch.cuda.is_available(), "CUDA unavailable: use CPU or update NVIDIA driver"',$Device)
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
