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
foreach ($file in @('RainyDUB.exe','portable.flag','frontend/dist/index.html')) {
    if (!(Test-Path (Join-Path $testDir $file))) { throw "Missing $file" }
}
Write-Host 'Installer smoke test passed'
}
Get-FileHash $setup -Algorithm SHA256
Move-Item $target 'out/staging'
New-Item -ItemType Directory $target -Force | Out-Null
Copy-Item $setup $target
