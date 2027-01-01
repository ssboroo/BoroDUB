# Exercise the real setup helpers without installing packages or downloading models.
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$path = Join-Path $PSScriptRoot 'install_mn_tts.ps1'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$tokens,[ref]$errors)
if ($errors.Count -gt 0) { throw ($errors | Out-String) }
$helpers = @('Invoke-NativeProbe','Run','Test-Python311','Find-Python311')
foreach ($name in $helpers) {
    $node = $ast.Find({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name},$true)
    if (!$node) { throw "Missing setup helper: $name" }
    . ([ScriptBlock]::Create($node.Extent.Text))
}
$Python = (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
if (!(Test-Python311 $Python)) { throw 'Python 3.11 probe failed' }
if (!(Find-Python311)) { throw 'Python 3.11 discovery failed' }
$value = Invoke-NativeProbe $Python @('-c',"import sys; print('warning',file=sys.stderr); print('ready')")
if ($value -ne 'ready') { throw 'Successful native probe failed on stderr' }
$value = Invoke-NativeProbe $Python @('-c',"import sys; print('error',file=sys.stderr); sys.exit(7)")
if ($null -ne $value) { throw 'Failed native probe must return null' }
if ($null -ne (Invoke-NativeProbe 'rainydub-missing-executable-12345.exe' @())) { throw 'Missing executable probe must return null' }
Run $Python @('-c',"import sys; print('warning',file=sys.stderr); print('success')")
$failed = $false
try { Run $Python @('-c',"import sys; print('expected failure',file=sys.stderr); sys.exit(7)") }
catch { $failed = $_.Exception.Message -match 'exit code 7' }
if (!$failed) { throw 'Run must report nonzero exit codes' }
Write-Host "Voice setup native-process regression tests passed on PowerShell $($PSVersionTable.PSVersion)"

# The intentionally failed child process must not set the CI step exit code.
exit 0
