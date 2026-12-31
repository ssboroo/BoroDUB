param([switch]$SelfTest)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$root=Join-Path $env:LOCALAPPDATA 'RainyDUBVoiceLab\data'
New-Item -ItemType Directory -Force $root | Out-Null
$f=New-Object Windows.Forms.Form
$f.Text='RainyDUB — судалгааны видео засварлагч'
$f.Size=New-Object Drawing.Size(760,780)
$f.AutoScroll=$true
$f.Height=[Math]::Min(780,[Windows.Forms.Screen]::PrimaryScreen.WorkingArea.Height)
$f.Width=[Math]::Min(760,[Windows.Forms.Screen]::PrimaryScreen.WorkingArea.Width)
$f.StartPosition='CenterScreen'
$f.Font=New-Object Drawing.Font('Segoe UI',10)
$f.BackColor=[Drawing.Color]::White
function Add-Control($type,$text,$x,$y,$w,$h){
 $c=New-Object "Windows.Forms.$type"
 $c.Text=$text;$c.SetBounds($x,$y,$w,$h);$f.Controls.Add($c);return $c
}
$title=Add-Control Label 'RainyDUB · Монгол дуу оруулалт' 24 12 435 38
$title.Font=New-Object Drawing.Font('Segoe UI',14,[Drawing.FontStyle]::Bold)
$language=Add-Control ComboBox '' 462 14 237 30
$language.DropDownStyle='DropDownList'
$language.Items.AddRange(@('Эх хэл · Автомат','Англи','Солонгос','Хятад','Япон','Орос','Франц','Герман','Испани','Итали','Португал','Турк','Хинди','Араб','Тай','Вьетнам','Индонез','Казах','Украин','Польш','Нидерланд'))
$language.SelectedIndex=0
$video=Add-Control Button 'Видео сонгох  ·  Олон хэл → Монгол  ·  Автомат CPU' 24 53 400 34
$styleBox=Add-Control ComboBox '' 435 56 264 30
$styleBox.DropDownStyle='DropDownList'
$styleBox.Items.AddRange(@('Олон хоолой · Автомат','Олон хоолой · Тайван','Олон хоолой · Баяртай','Олон хоолой · Гунигтай','Олон хоолой · Шийдэмгий','Нэг хоолой · MMS'))
$styleBox.SelectedIndex=0
$video.BackColor=[Drawing.Color]::FromArgb(193,232,255)
$video.Add_Click({
 try{
  if(!$agree.Checked){throw 'Арилжааны бус нөхцөлийг зөвшөөрнө үү.'}
  if($script:proc -and !$script:proc.HasExited){throw 'Өмнөх ажил дуусахыг хүлээнэ үү.'}
  $pick=New-Object Windows.Forms.OpenFileDialog
  $pick.Filter='Видео|*.mp4;*.mkv;*.mov;*.avi;*.webm'
  if($pick.ShowDialog() -ne 'OK'){return}
  $save=New-Object Windows.Forms.SaveFileDialog
  $save.Filter='MP4|*.mp4'
  $save.FileName=[IO.Path]::GetFileNameWithoutExtension($pick.FileName)+'-mn.mp4'
  if($save.ShowDialog() -ne 'OK'){return}
  if((Test-Path $save.FileName) -or (Test-Path ([IO.Path]::ChangeExtension($save.FileName,'srt')))){throw 'Өөр нэр сонгоно уу.'}
  if([Windows.Forms.MessageBox]::Show('Эхний удаа хэдэн ГБ загвар татна. Эх дууг үлдээвэл гадаад яриа сул сонсогдож болно. Зөвхөн ашиглах зөвшөөрөлтэй хоолой сонгоно уу. MP4 болон SRT хадгална.','RainyDUB','OKCancel') -ne 'OK'){return}
  $env:PYTHONUTF8='1'
  $env:RD_LANG=@('auto','en','ko','zh','ja','ru','fr','de','es','it','pt','tr','hi','ar','th','vi','id','kk','uk','pl','nl')[$language.SelectedIndex]
  $env:RD_STYLE=@('auto','calm','joy','sad','firm','single')[$styleBox.SelectedIndex]
  $env:RD_REVIEW=if($review.Checked){'1'}else{'0'}
  $env:RD_BED=if($bed.Checked){'1'}else{'0'}
  $env:RD_AUTHORIZED='1'
  $script:movie=$save.FileName
  Start-VoiceProcess "$PSScriptRoot\python312\python.exe" @('-I',(Quote "$PSScriptRoot\video_cpu.py"),'start',(Quote $pick.FileName),(Quote "$root\Auto3"),(Quote $script:movie)) 'video'
 }catch{[Windows.Forms.MessageBox]::Show($_.Exception.Message)|Out-Null}
})
$engine=Add-Control ComboBox '' 24 90 415 32
$engine.DropDownStyle='DropDownList'
$engine.Items.AddRange(@('Kitten Mongolian (CPU)','OmniVoice','OronTTS','Mongolian VITS','Meta MMS Mongolian'))
$engine.SelectedIndex=0
$device=Add-Control ComboBox '' 459 90 240 32
$device.DropDownStyle='DropDownList';$device.Items.AddRange(@('CPU','CUDA'));$device.SelectedIndex=0
$null=Add-Control Label 'Монгол бичвэр' 24 130 700 22
$body=Add-Control TextBox 'Сайн байна уу. Өнөөдөр тантай уулзсандаа баяртай байна.' 24 155 675 66
$review=Add-Control CheckBox 'Дүр, орчуулга, өнгө аясыг мөрөөр засах' 24 226 358 32
$review.Checked=$true
$bed=Add-Control CheckBox 'Эх дууг намсгаж үлдээх' 390 226 300 32
$bed.Checked=$true
$body.Multiline=$true;$body.ScrollBars='Vertical'
$null=Add-Control Label 'Зөвшөөрөлтэй жишээ WAV (Kitten, OmniVoice)' 24 264 675 24
$ref=Add-Control TextBox '' 24 290 540 30
$browse=Add-Control Button 'Сонгох' 575 289 124 32
$browse.Add_Click({$d=New-Object Windows.Forms.OpenFileDialog;$d.Filter='WAV (*.wav)|*.wav';if($d.ShowDialog() -eq 'OK'){$ref.Text=$d.FileName};$d.Dispose()})
$null=Add-Control Label 'Жишээ ярианы бичвэр (OmniVoice)' 24 329 675 24
$rt=Add-Control TextBox '' 24 355 675 30
$null=Add-Control Label 'Хоолой: Oron = female / male, VITS = 0–77' 24 391 675 24
$speaker=Add-Control TextBox '' 24 418 220 28
$agree=Add-Control CheckBox 'Зөвхөн арилжааны бус туршилтад, зөвшөөрөлтэй хоолой ашиглана.' 24 453 700 35
$prep=Add-Control Button '1. Загвар бэлдэх' 24 495 205 38
$gen=Add-Control Button '2. Дуу үүсгэх' 240 495 205 38
$play=Add-Control Button 'WAV нээх' 456 495 120 38
$folder=Add-Control Button 'Файлууд' 585 495 114 38
$status=Add-Control Label 'Бэлэн. CPU горимыг санал болгож байна.' 24 545 675 25
$log=Add-Control TextBox '' 24 574 675 83
$log.Multiline=$true;$log.ReadOnly=$true;$log.ScrollBars='Vertical'
$script:proc=$null;$script:lastWav=$null;$script:kind=''
function Key { return @('kitten','omnivoice','oron','vits','mms')[$engine.SelectedIndex] }
function Device { if((Key) -eq 'kitten'){return 'cpu'};return $device.Text.ToLowerInvariant() }
function Quote([string]$s){return '"'+$s.Replace('"','\"')+'"'}
function Start-VoiceProcess($exe,[string[]]$processArguments,$kind){
 $script:kind=$kind;$script:stdout=Join-Path $root 'stdout.log';$script:stderr=Join-Path $root 'stderr.log'
 $script:proc=Start-Process -FilePath $exe -ArgumentList ($processArguments -join ' ') -RedirectStandardOutput $script:stdout -RedirectStandardError $script:stderr -WindowStyle Hidden -PassThru
 $video.Enabled=$false;$prep.Enabled=$false;$gen.Enabled=$false;$engine.Enabled=$false;$device.Enabled=$false;$status.Text='Ажиллаж байна…'
}
function Read-Log($path){if(!(Test-Path $path)){return ''};try{return [IO.File]::ReadAllText($path)}catch{return ''}}
$timer=New-Object Windows.Forms.Timer;$timer.Interval=1000
$timer.Add_Tick({
 if($null -eq $script:proc){return}
 $s=(Read-Log $script:stdout)+"`r`n"+(Read-Log $script:stderr)
 if($s.Length -gt 3000){$s=$s.Substring($s.Length-3000)}
 $log.Text=$s;$log.SelectionStart=$log.TextLength;$log.ScrollToCaret()
 if($script:proc.HasExited){
  $code=$script:proc.ExitCode;$script:proc=$null;$video.Enabled=$true;$prep.Enabled=$true;$gen.Enabled=$true;$engine.Enabled=$true;$device.Enabled=($engine.SelectedIndex -ne 0)
  if($code -eq 0){$status.Text='Амжилттай.';if($script:kind -eq 'video'){Start-Process explorer.exe -ArgumentList ('/select,'+(Quote $script:movie))};if($script:kind -eq 'gen' -and (Test-Path $script:lastWav)){$play.Enabled=$true}}
  else{$status.Text="Алдаа ($code). Доорх бүртгэлийг шалгана уу."}
 }
})
$timer.Start()
$plain=Add-Control Button 'Загваргүйгээр засварлагч нээх' 455 10 244 40
$plain.Add_Click({
 try{
  if($script:editor -and !$script:editor.HasExited){throw 'Нээлттэй засварлагчаа эхлээд хаана уу.'}
  foreach($name in @('ROOT','VOICE','DEVICE','SPEAKER','CONSENT')){[Environment]::SetEnvironmentVariable("RAINYDUB_RESEARCH_$name",$null,'Process')}
  $script:editor=Start-Process -FilePath (Join-Path $PSScriptRoot 'RainyDUB.exe') -WorkingDirectory $PSScriptRoot -PassThru
  $status.Text='Засварлагчийг нээж байна. Дуу үүсгэхэд загвар шаардлагатай.'
 }catch{[Windows.Forms.MessageBox]::Show($_.Exception.Message)|Out-Null}
})
$engine.Add_SelectedIndexChanged({$speaker.Clear();$device.SelectedIndex=0;$device.Enabled=($engine.SelectedIndex -ne 0)})
$device.Enabled=$false
$openEditor=Add-Control Button '3. RainyDUB видео засварлагч нээх' 24 670 675 42
$openEditor.BackColor=[Drawing.Color]::FromArgb(220,235,255)
$script:editor=$null
$play.Enabled=$false
$prep.Add_Click({
 try{
 if(!$agree.Checked){throw 'Арилжааны бус нөхцөлийг зөвшөөрнө үү.'}
 $k=Key;$d=Device
 $env:PYTHONUTF8='1'
 Start-VoiceProcess 'powershell.exe' @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Quote "$PSScriptRoot\PrepareDemo.ps1"),'-Root',(Quote $root),'-Engine',$k,'-Device',$d) 'prep'
 }catch{[Windows.Forms.MessageBox]::Show($_.Exception.Message)|Out-Null}
})
$gen.Add_Click({
 try{
 if(!$agree.Checked){throw 'Арилжааны бус нөхцөлийг зөвшөөрнө үү.'}
 $k=Key;$d=Device
 Copy-Item "$PSScriptRoot\voice_lab\worker.py" (Join-Path $root "worker.py") -Force
  if(!(Test-Path (Join-Path $root "$k-$d.ready"))){throw 'Эхлээд загвараа бэлдэнэ үү.'}
 if([string]::IsNullOrWhiteSpace($body.Text)){throw 'Бичвэрээ оруулна уу.'}
 if($k -in @('kitten','omnivoice') -and !(Test-Path $ref.Text -PathType Leaf)){throw 'Жишээ WAV файлаa сонгоно уу.'}
 if($k -eq 'omnivoice' -and [string]::IsNullOrWhiteSpace($rt.Text)){throw 'Жишээ ярианы бичвэрээ оруулна уу.'}
 $inp=Join-Path $root 'input.json'
 $json=@{research_only=$true;consented_reference=$true;text=$body.Text;ref=$ref.Text;ref_text=$rt.Text}|ConvertTo-Json -Compress
 [IO.File]::WriteAllText($inp,$json,(New-Object Text.UTF8Encoding($false)))
 $script:lastWav=Join-Path $root ("voice-"+(Get-Date -Format 'yyyyMMdd-HHmmss')+".wav")
 $py=Join-Path $root "venv-$k\Scripts\python.exe"
 $env:PYTHONUTF8='1'
 $a=@((Quote (Join-Path $root 'worker.py')),'--engine',$k,'--model',(Quote (Join-Path $root $k)),'--frontend',(Quote (Join-Path $root 'kitten-frontend\code')),'--device',$d,'--input',(Quote $inp),'--output',(Quote $script:lastWav))
 if($speaker.Text.Trim()){$a+=@('--speaker',(Quote $speaker.Text.Trim()))}
 Start-VoiceProcess $py $a 'gen'
 }catch{[Windows.Forms.MessageBox]::Show($_.Exception.Message)|Out-Null}
})
$play.Add_Click({if($script:lastWav -and (Test-Path $script:lastWav)){Invoke-Item $script:lastWav}})
$folder.Add_Click({Invoke-Item $root})
$openEditor.Add_Click({
 try{
  if(!$agree.Checked){throw 'Арилжааны бус нөхцөлийг зөвшөөрнө үү.'}
  if($script:proc -and !$script:proc.HasExited){throw 'Загвар бэлдэх ажил дуусахыг хүлээнэ үү.'}
  if($script:editor -and !$script:editor.HasExited){throw 'Өмнөх RainyDUB цонхыг хаагаад дахин нээнэ үү.'}
  $k=Key;$d=Device
  Copy-Item "$PSScriptRoot\voice_lab\worker.py" (Join-Path $root "worker.py") -Force
  if(!(Test-Path (Join-Path $root "$k-$d.ready"))){throw 'Эхлээд загвараа бэлдэнэ үү.'}
  $exe=Join-Path $PSScriptRoot 'RainyDUB.exe'
  if(!(Test-Path $exe)){throw 'Видео засварлагчийн файл байхгүй байна.'}
  $env:RAINYDUB_RESEARCH_ROOT=$root
  $env:RAINYDUB_RESEARCH_VOICE=$k
  $env:RAINYDUB_RESEARCH_DEVICE=$d
  $env:RAINYDUB_RESEARCH_SPEAKER=$speaker.Text.Trim()
  $env:RAINYDUB_RESEARCH_CONSENT='1'
  $script:editor=Start-Process -FilePath $exe -WorkingDirectory $PSScriptRoot -PassThru
  $status.Text='Видео засварлагч нээгдлээ. Монгол хэл, дотоод дууны горим сонгоно.'
 }catch{[Windows.Forms.MessageBox]::Show($_.Exception.Message)|Out-Null}
})
$f.Add_FormClosing({param($sender,$e) if($script:proc -and !$script:proc.HasExited){$e.Cancel=$true;[Windows.Forms.MessageBox]::Show('Ажил дуусахыг хүлээнэ үү.')|Out-Null}})
if($SelfTest){
 $timer.Stop()
 $f.Show()
 [Windows.Forms.Application]::DoEvents()
 if(!$plain.Visible -or !$openEditor.Enabled -or (Key) -ne 'kitten'){throw 'Launcher smoke test failed'}
 $root=Join-Path $env:TEMP 'Rainy Test зай'
 New-Item -ItemType Directory -Force $root | Out-Null
 Start-VoiceProcess (Join-Path $PSScriptRoot 'python312\python.exe') @('-I','-c','"import sys;print(len(sys.argv));assert len(sys.argv)==2"',(Quote $root)) 'check'
 if(!$script:proc.WaitForExit(15000)){throw 'Launcher timed out'}
 if((Read-Log $script:stdout).Trim() -ne '2'){throw 'Child argument check failed'}
 $f.Close()
 exit 0
}
[void]$f.ShowDialog()
