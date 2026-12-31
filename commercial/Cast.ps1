param([string]$Table,[switch]$SelfTest)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$items=[object[]](Get-Content -LiteralPath $Table -Raw -Encoding UTF8 | ConvertFrom-Json)
$window=New-Object Windows.Forms.Form
$window.Text='RainyDUB · Дүр ба жүжиглэлт'
$window.Width=[Math]::Min(1180,[Windows.Forms.Screen]::PrimaryScreen.WorkingArea.Width)
$window.Icon=[Drawing.Icon]::ExtractAssociatedIcon((Join-Path $PSScriptRoot 'RainyDUB.exe'))
$window.Height=[Math]::Min(650,[Windows.Forms.Screen]::PrimaryScreen.WorkingArea.Height)
$window.StartPosition='CenterScreen'
$window.Font=New-Object Drawing.Font('Segoe UI',10)
$grid=New-Object Windows.Forms.DataGridView
$grid.Dock='Fill'
$grid.RowHeadersVisible=$false
$grid.AllowUserToAddRows=$false
$grid.AllowUserToDeleteRows=$false
$grid.RowTemplate.Height=55
$grid.DefaultCellStyle.WrapMode='True'
$grid.BackgroundColor=[Drawing.Color]::White
$grid.AutoSizeColumnsMode='Fill'
$keys=@('auto','natural','question','calm','joy','sad','firm','anger','fear','surprise','tender','tense')
$labels=@('Автомат','Энгийн','Асуух','Тайван','Баяртай','Гунигтай','Шийдэмгий','Ууртай','Айсан','Гайхсан','Энхрий','Түгшсэн')
foreach($label in @('Секунд','Дүр','Эх яриа','Монгол орчуулга','Өнгө аяс','Хүч','Хоолой')){
 if($label -in @('Өнгө аяс','Хүч','Хоолой')){
  $col=New-Object Windows.Forms.DataGridViewComboBoxColumn
  if($label -eq 'Хоолой'){$col.Items.AddRange([object[]]@(0..77 | ForEach-Object { [string]$_ }))}elseif($label -eq 'Хүч'){$col.Items.AddRange([object[]]@('1','2','3'))}else{$col.Items.AddRange([object[]]$labels)}
 }else{$col=New-Object Windows.Forms.DataGridViewTextBoxColumn}
 $col.HeaderText=$label
 $col.SortMode='NotSortable'
 $col.ReadOnly=($label -in @('Секунд','Эх яриа'))
 $col.FillWeight=@(65,80,265,300,130,55,82)[$grid.Columns.Count]
 [void]$grid.Columns.Add($col)
}
foreach($it in $items){
 $n=$grid.Rows.Add([object[]]@([string]$it.start,[string]$it.role,[string]$it.source,[string]$it.text,$labels[[array]::IndexOf($keys,$it.emotion)],[string]$it.strength,[string]$it.voice))
 if($it.match -gt .55 -and $it.match -lt .77){$grid.Rows[$n].Cells[1].Style.BackColor=[Drawing.Color]::LightYellow}
}
$info=New-Object Windows.Forms.Label
$info.Text='Ижил дүрд ижил нэр, хоолойн дугаар өгнө. Шар нүдтэй мөрүүдийн дүрийг нягтлаарай. Хүч 1 — зөөлөн, 3 — тод.'
$info.Dock='Top'
$info.Height=42
$ok=New-Object Windows.Forms.Button
$ok.Dock='Bottom'
$ok.Height=48
$ok.Text='Хадгалаад монгол дуу үүсгэх'
$ok.Add_Click({
 [void]$grid.EndEdit()
 for($i=0;$i -lt $items.Count;$i++){
  $cells=$grid.Rows[$i].Cells
  $role=([string]$cells[1].Value).Trim()
  $line=([string]$cells[3].Value).Trim()
  if(!$role -or !$line){[void][Windows.Forms.MessageBox]::Show('Дүр болон орчуулгаа бөглөнө үү.');return}
  $items[$i].role=$role
  $items[$i].text=$line
  $items[$i].emotion=$keys[[array]::IndexOf($labels,[string]$cells[4].Value)]
  $items[$i].voice=[string]$cells[6].Value
  $items[$i].strength=[int]$cells[5].Value
 }
 [IO.File]::WriteAllText($Table,(ConvertTo-Json -InputObject $items -Depth 5 -Compress),(New-Object Text.UTF8Encoding($false)))
 $window.DialogResult='OK'
})
$window.Controls.AddRange([Windows.Forms.Control[]]@($grid,$info,$ok))
if($SelfTest){$window.Show();[Windows.Forms.Application]::DoEvents();$grid.Rows[0].Cells[1].Value='Дүр А';$grid.Rows[0].Cells[4].Value='Гайхсан';$ok.PerformClick();if($window.DialogResult -ne 'OK'){throw 'Edit failed'};$window.Close();exit 0}
if($window.ShowDialog() -ne 'OK'){exit 2}
