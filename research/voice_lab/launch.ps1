param(
 [Parameter(Mandatory=$true)][ValidateSet("kitten","omnivoice","oron","vits","mms")][string]$Engine,
 [Parameter(Mandatory=$true)][string]$Root,
 [Parameter(Mandatory=$true)][string]$Exe,
 [ValidateSet("cpu","cuda")][string]$Device = "cpu",
 [string]$Speaker = "",
 [switch]$NonCommercial,
 [switch]$ConsentedReferences
)
$ErrorActionPreference='Stop'
if (!$NonCommercial -or !$ConsentedReferences) { throw 'Noncommercial use and consent of all source voices required.' }
if (!(Test-Path $Exe)) { throw 'Use the RainyDUB executable built from the research/voice-lab branch.' }
$env:RAINYDUB_RESEARCH_ROOT=[System.IO.Path]::GetFullPath($Root)
$env:RAINYDUB_RESEARCH_VOICE=$Engine
$env:RAINYDUB_RESEARCH_DEVICE=$Device
$env:RAINYDUB_RESEARCH_SPEAKER=$Speaker
$env:RAINYDUB_RESEARCH_CONSENT='1'
& $Exe
