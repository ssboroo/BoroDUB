param(
    [ValidateSet('All','OmniVoice','Khalkha','Kitten')][string]$Engine='All',
    [ValidateSet('CPU','CUDA')][string]$Device='CUDA',
    [string]$Python='python',
    [string]$ModelsRoot='',
    [switch]$Bootstrap
)
$ErrorActionPreference = 'Stop'
$tools = $PSScriptRoot
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$env:PYTHONUTF8 = '1'
$env:PYTHONUNBUFFERED = '1'
$env:PIP_NO_INPUT = '1'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
$env:PIP_DEFAULT_TIMEOUT = '60'
$env:PIP_RETRIES = '5'
$env:GIT_TERMINAL_PROMPT = '0'

# Windows PowerShell treats redirected native stderr as ErrorRecord. In a probe,
# an absent Python version or a broken import is a negative result, not fatal.
function Invoke-NativeProbe([string]$Exe, [string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    try {
        $command = Get-Command -Name $Exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if (!$command) { return $null }
        $lines = & $command.Source @Arguments 2>$null
        $exitCode = $LASTEXITCODE
        if ($exitCode -ne 0) { return $null }
        return ($lines | Select-Object -Last 1)
    } catch {
        return $null
    }
}
function Run([string]$Exe, [string[]]$Arguments) {
    $command = Get-Command -Name $Exe -CommandType Application -ErrorAction Stop | Select-Object -First 1
    if (!$command) { throw "Executable not found: $Exe" }
    # Do not turn pip/git diagnostic stderr into a terminating PS5.1 exception.
    # Always enforce the native program's exit status instead.
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    & $command.Source @Arguments 2>&1 | Out-Host
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) { throw "$Exe failed (exit code $exitCode). See the preceding installation log." }
}
function Test-Python311([string]$Exe) {
    $result = Invoke-NativeProbe $Exe @('-c','import sys; print(int(sys.version_info[:2]==(3,11) and sys.maxsize>2**32))')
    return ([string]$result -eq '1')
}
function Find-Python311 {
    $paths = @($Python, "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe", "$env:ProgramFiles\Python311\python.exe", 'python.exe')
    foreach ($p in $paths) {
        $command = Get-Command -Name $p -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($command -and $command.Source -notlike '*\WindowsApps\*' -and (Test-Python311 $command.Source)) {
            return $command.Source
        }
    }
    $found = Invoke-NativeProbe 'py.exe' @('-3.11','-c','import sys; print(sys.executable)')
    if ($found -and (Test-Python311 ([string]$found))) { return [string]$found }
    return $null
}
function Install-Prerequisite([string]$Id) {
    $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$winget) { throw "Windows App Installer (winget) is required to install $Id. Install it or the prerequisite manually." }
    Write-Host "Installing prerequisite: $Id"
    Run $winget.Source @('install','--id',$Id,'--exact','--source','winget','--scope','user','--accept-package-agreements','--accept-source-agreements','--disable-interactivity','--silent')
}
function Find-Git {
    foreach ($dir in @("$env:LOCALAPPDATA\Programs\Git\cmd", "$env:ProgramFiles\Git\cmd")) {
        if (Test-Path -LiteralPath "$dir\git.exe") { $env:PATH = "$dir;$env:PATH"; break }
    }
    return (Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1)
}

if ($Bootstrap) {
    $existing = Find-Python311
    if (!$existing) {
        try { Install-Prerequisite 'Python.Python.3.11' }
        catch {
            $existing = Find-Python311
            if (!$existing) { throw }
        }
        $existing = Find-Python311
    }
    if (!$existing) { throw '64-bit Python 3.11 was not found after installation.' }
    $Python = $existing
    $git = Find-Git
    if (!$git) {
        try { Install-Prerequisite 'Git.Git' }
        catch {
            $git = Find-Git
            if (!$git) { throw }
        }
        $git = Find-Git
    }
    if (!$git) { throw 'Git could not be located after installation.' }
} else {
    $existing = Find-Python311
    if (!$existing) { throw '64-bit Python 3.11 is required. Run this script with -Bootstrap to install prerequisites.' }
    $Python = $existing
    $git = Find-Git
    if (!$git) { throw 'Git is required. Run this script with -Bootstrap to install prerequisites.' }
}
Write-Host "Python: $Python"
Write-Host "Git: $($git.Source)"
$models = if ($ModelsRoot) { Join-Path $ModelsRoot 'mn-research' } else { [IO.Path]::GetFullPath((Join-Path $tools '..\..\models\mn-research')) }
New-Item -ItemType Directory -Force $models | Out-Null
$index = if ($Device -eq 'CUDA') { 'https://download.pytorch.org/whl/cu128' } else { 'https://download.pytorch.org/whl/cpu' }

function Confirm-Torch([string]$Exe) {
    # Verify actual execution rather than relying on package metadata or a DLL filename.
    Run $Exe @('-c',"import torch,torchaudio,sys; gpu=sys.argv[1]=='CUDA'; assert (torch.version.cuda is not None)==gpu, 'Wrong PyTorch build'; assert not gpu or torch.cuda.is_available(), 'CUDA unavailable: choose CPU or update NVIDIA driver'; d='cuda:0' if gpu else 'cpu'; assert torch.ones(1,device=d).item()==1; print('PyTorch verified:',torch.__version__,d)",$Device)
}
function Env([string]$Name) {
    $dir = Join-Path $tools $Name
    $exe = Join-Path $dir 'Scripts\python.exe'
    # A failed or interrupted install must not be reported as a verified runtime.
    $marker = Join-Path $dir 'rainydub-device.txt'
    if (Test-Path -LiteralPath $marker) { Remove-Item -LiteralPath $marker -Force }
    if (!(Test-Path -LiteralPath $exe)) {
        Write-Host "Creating Python environment: $Name"
        Run $Python @('-m','venv',$dir)
    } elseif (!(Test-Python311 $exe)) {
        Write-Host "Repairing Python environment: $Name"
        Run $Python @('-m','venv','--upgrade',$dir)
    }
    if (!(Test-Python311 $exe)) {
        throw "The $Name environment is damaged. Close RainyDUB, rename that environment folder, and retry. Model files need not be removed."
    }
    $pip = Invoke-NativeProbe $exe @('-m','pip','--version')
    if (!$pip) { Run $exe @('-m','ensurepip','--upgrade') }
    Run $exe @('-m','pip','install','--upgrade','pip')
    Write-Host "Installing PyTorch ($Device)"
    $wantCuda = if ($Device -eq 'CUDA') { '1' } else { '0' }
    $currentCuda = Invoke-NativeProbe $exe @('-c',"import importlib.util; s=importlib.util.find_spec('torch'); print(-1 if s is None else int(__import__('torch').version.cuda is not None))")
    $argsTorch = @('-m','pip','install','torch==2.8.0','torchaudio==2.8.0','--index-url',$index)
    # Reinstall if the existing import fails or CPU/CUDA wheels differ.
    if ($null -eq $currentCuda -or ("$currentCuda" -in @('0','1') -and "$currentCuda" -ne $wantCuda)) { $argsTorch += '--force-reinstall' }
    Run $exe $argsTorch
    Confirm-Torch $exe
    Run $exe @('-m','pip','install','huggingface_hub','soundfile','numpy')
    return $exe
}
function Download([string]$Exe,[string]$Id,[string]$Dir,[string]$Revision='main') {
    Write-Host "Downloading $Id"
    $code = "import sys,json; from pathlib import Path; from huggingface_hub import HfApi,snapshot_download; repo,path,revision=sys.argv[1:]; sha=HfApi().model_info(repo,revision=revision).sha; snapshot_download(repo_id=repo,revision=sha,local_dir=path); Path(path,'rainydub-model.json').write_text(json.dumps({'repo':repo,'revision':sha}),encoding='utf-8')"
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
    Confirm-Torch $omni
    Run $omni @('-c','import soundfile,peft; from omnivoice.models.omnivoice import OmniVoice; print(OmniVoice.__name__)')
    Set-Content -LiteralPath (Join-Path $tools 'omni-env/rainydub-device.txt') -Value $Device -Encoding ascii
}
if ($Engine -in @('All','Kitten')) {
    $kitten = Env 'kitten-env'
    $teacher = Join-Path $models 'kitten-teacher'
    $style = Join-Path $models 'StyleTTS2'
    Download $kitten 'sergei10a/mongolian-tts-voice-clone-kitten-teacher' $teacher
    if (!(Test-Path -LiteralPath "$style\.git")) { Run $git.Source @('clone','https://github.com/yl4579/StyleTTS2.git',$style) }
    Run $kitten @('-m','pip','install','-r',"$teacher\code\requirements.txt")
    Run $kitten @('-m','pip','check')
    Confirm-Torch $kitten
    Set-Content -LiteralPath (Join-Path $tools 'kitten-env/rainydub-device.txt') -Value $Device -Encoding ascii
}
Write-Host 'Research model setup verified. Select a voice engine and test speech in RainyDUB. Model licenses: CC BY-NC. Use authorized voices only.'
