param([string]$Root)
$ErrorActionPreference='Stop'
$files=@((Join-Path $Root 'installer/modern.ps1'),(Join-Path $Root 'installer/common.ps1'))+@(Get-ChildItem -LiteralPath (Join-Path $Root 'installer/h024') -Filter '*.ps1'|ForEach-Object {$_.FullName})
$rows=New-Object 'System.Collections.Generic.List[object]'
foreach($path in $files){
 $text=[IO.File]::ReadAllText($path);$tokens=$null;$errors=$null;$ast=[Management.Automation.Language.Parser]::ParseInput($text,[ref]$tokens,[ref]$errors)
 if($errors.Count){throw ('PowerShell sözdizimi hatası: '+$path+' '+($errors.Message -join '; '))}
 $areas=New-Object 'System.Collections.Generic.List[object]'
 foreach($command in $ast.FindAll({param($node)$node -is [Management.Automation.Language.CommandAst]},$true)){
  $name=$command.GetCommandName();$index=if($name -eq 'H024-Fail'){2}elseif($name -in @('Write-Host','Read-Host')){1}else{-1}
  if($index -gt 0 -and $command.CommandElements.Count -gt $index -and $command.CommandElements[$index] -isnot [Management.Automation.Language.CommandParameterAst]){$areas.Add($command.CommandElements[$index])}
 }
 foreach($node in $ast.FindAll({param($node)$node -is [Management.Automation.Language.ThrowStatementAst] -or $node -is [Management.Automation.Language.AssignmentStatementAst]},$true)){
  if($node -is [Management.Automation.Language.ThrowStatementAst]){if($node.Pipeline){$areas.Add($node.Pipeline)}}
  elseif($node.Left.Extent.Text -match '(?i)(Message|Title|Filter|\$(status|issues))$'){$areas.Add($node.Right)}
 }
 $seen=@{}
 foreach($area in $areas){
  foreach($node in $area.FindAll({param($node)$node -is [Management.Automation.Language.StringConstantExpressionAst] -or $node -is [Management.Automation.Language.ExpandableStringExpressionAst]},$true)){
   if($node -is [Management.Automation.Language.StringConstantExpressionAst] -and $node.StringConstantType -eq 'BareWord'){continue}
   if([IO.Path]::GetFileName($path) -eq 'install.ps1' -and $node.Value -ceq 'Türkçe kurulum arayüzü yüklenemedi. Paketi yeniden çıkarıp KUR.bat dosyasını çalıştırın.'){continue}
   $parent=$node.Parent;$skip=$false
   while($parent){
    if($parent -is [Management.Automation.Language.ExpandableStringExpressionAst] -or ($parent -is [Management.Automation.Language.CommandAst] -and $parent.GetCommandName() -in @('L11-T','Get-L135Text'))){$skip=$true;break}
    $parent=$parent.Parent
   }
   if($skip -or $seen.ContainsKey($node.Extent.StartOffset)){continue};$seen[$node.Extent.StartOffset]=$true
   $nested=@();if($node -is [Management.Automation.Language.ExpandableStringExpressionAst]){$nested=@($node.NestedExpressions|ForEach-Object {$_.Extent.Text})}
   $rows.Add(@{path=$path;start=$node.Extent.StartOffset;end=$node.Extent.EndOffset;value=$node.Value;nested=$nested})
  }
 }
}
ConvertTo-Json -InputObject @($rows.ToArray()) -Depth 10 -Compress
