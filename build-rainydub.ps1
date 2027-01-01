$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Checked {
    param([string]$Tool, [string[]]$Arguments)
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed with $LASTEXITCODE" }
}
$testBin = Join-Path ([System.IO.Path]::GetTempPath()) ('rainydub-recovery-' + [Guid]::NewGuid().ToString() + '.exe')
try {
    Invoke-Checked rustc @('--edition=2021','--test','crates/dub-llm/src/recovery.rs','-o',$testBin)
    & $testBin
    if ($LASTEXITCODE -ne 0) { throw 'CUDA recovery tests failed' }
} finally { if (Test-Path $testBin) { Remove-Item $testBin } }
$lockTestBin = Join-Path ([System.IO.Path]::GetTempPath()) ('rainydub-dll-lock-' + [Guid]::NewGuid().ToString() + '.exe')
try {
    Invoke-Checked rustc @('--edition=2021','--test','crates/dub-server/src/install_file.rs','-o',$lockTestBin)
    & $lockTestBin
    if ($LASTEXITCODE -ne 0) { throw 'Windows DLL replacement regression tests failed' }
} finally { if (Test-Path $lockTestBin) { Remove-Item $lockTestBin } }
Invoke-Checked cargo @('test','-p','dub-server','--lib','archive_recovery_','--','--nocapture')
if (!(Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Invoke-Checked choco @('install','ffmpeg','-y','--no-progress') }
Invoke-Checked cargo @('test','-p','dub-server','--lib','audio_preservation_','--','--nocapture')
Push-Location frontend
try {
    Invoke-Checked npm.cmd @('ci')
    Invoke-Checked npm.cmd @('run','build')
    Invoke-Checked npm.cmd @('test')
} finally { Pop-Location }
Push-Location desktop
try {
    Invoke-Checked npm.cmd @('ci')
    Invoke-Checked npm.cmd @('run','build')
} finally { Pop-Location }

$target = Join-Path $PSScriptRoot 'out/RainyDUB'
if (Test-Path $target) { throw "Move existing $target before packaging, to preserve models and projects." }
$release = 'desktop/src-tauri/target/release'
$binary = @('RainyDUB.exe','dub-studio-desktop.exe','Dub-Studio.exe') |
    ForEach-Object { Join-Path $release $_ } | Where-Object { Test-Path $_ } | Select-Object -First 1
if (!$binary) { throw 'RainyDUB executable missing after the desktop build.' }
New-Item -Type Directory -Path $target,"$target/frontend","$target/models" -Force | Out-Null
Copy-Item $binary "$target/RainyDUB.exe"
Copy-Item frontend/dist "$target/frontend/dist" -Recurse
Copy-Item fonts "$target/fonts" -Recurse
Copy-Item LICENSE,README.md $target
New-Item -ItemType File "$target/portable.flag" | Out-Null
New-Item -ItemType File "$target/models/.empty" | Out-Null
# Ship an isolated CPU-only translation runtime, without PyTorch or a system Python dependency.
$runtime = "$target/tools/madlad"
$archive = Join-Path ([System.IO.Path]::GetTempPath()) ('rainydub-python-' + [Guid]::NewGuid().ToString() + '.zip')
try {
    Invoke-Checked curl.exe @('-fL','--retry','3','-o',$archive,'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip')
    if ((Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3') { throw 'Embedded Python checksum mismatch' }
    Expand-Archive $archive -DestinationPath $runtime
} finally { if (Test-Path $archive) { Remove-Item $archive } }
Set-Content "$runtime/python312._pth" @('python312.zip','.','Lib\site-packages','import site') -Encoding ascii
Invoke-Checked python @('-m','pip','install','--target',"$runtime/Lib/site-packages",'--only-binary=:all:','--no-deps','ctranslate2==4.9.5','tokenizers==0.22.1','numpy==2.2.6','PyYAML==6.0.3','sentencepiece==0.2.3')
Copy-Item scripts/madlad_worker.py "$runtime/madlad_worker.py"
Copy-Item scripts/argos_worker.py "$runtime/argos_worker.py"
New-Item -ItemType Directory -Force "$target/tools/mn-tts" | Out-Null
Copy-Item scripts/mn_tts_worker.py "$target/tools/mn-tts/mn_tts_worker.py"
Copy-Item scripts/create_mn_voices.py "$target/tools/mn-tts/create_mn_voices.py"
Copy-Item scripts/install_mn_tts.ps1 "$target/tools/mn-tts/install.ps1"
Copy-Item docs/MN_RESEARCH_VOICES.md "$target/MN_RESEARCH_VOICES.md"
Invoke-Checked "$runtime/python.exe" @('-I','-c',"from tokenizers import Tokenizer; import ctranslate2, sentencepiece; assert hasattr(Tokenizer, 'encode'); assert 'int8' in ctranslate2.get_supported_compute_types('cpu')")
Get-FileHash "$target/RainyDUB.exe" -Algorithm SHA256

$iscc = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
if (!(Test-Path $iscc)) {
    Invoke-Checked choco @('install','innosetup','-y','--no-progress')
}
Invoke-Checked $iscc @('RainyDUB.iss')
$setup = 'out/Installer/RainyDUB-Setup-x64.exe'
if ($env:CI) {
$testDir = Join-Path ([System.IO.Path]::GetTempPath()) 'RainyDUB-Smoke'
$proc = Start-Process $setup -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',('/DIR="' + $testDir + '"')) -Wait -PassThru
if ($proc.ExitCode -ne 0) { throw 'Install test failed' }
foreach ($file in @('RainyDUB.exe','portable.flag','frontend/dist/index.html','tools/madlad/python.exe','tools/madlad/madlad_worker.py','tools/madlad/argos_worker.py','tools/mn-tts/mn_tts_worker.py','tools/mn-tts/create_mn_voices.py','tools/mn-tts/install.ps1','MN_RESEARCH_VOICES.md')) {
    if (!(Test-Path (Join-Path $testDir $file))) { throw "Missing $file" }
}
Write-Host 'Installer smoke test passed'
}
Get-FileHash $setup -Algorithm SHA256
Move-Item $target 'out/staging'
New-Item -ItemType Directory $target -Force | Out-Null
Copy-Item $setup $target
