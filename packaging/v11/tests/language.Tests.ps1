param([string]$Source)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/tr.ps1')
$probes=[object[]]@(0..15|ForEach-Object {'Çığ [ölçü] İŞĞÜÖÇ ıi'})
foreach($entry in $script:L11TurkishCatalog.PSObject.Properties){
 $actual=L11-T $entry.Name $probes
 if(-not $actual -or $actual.Contains([string][char]0xFFFD)){throw ('Invalid translation: '+$entry.Name)}
}
$rejected=$false;try{L11-T 'MISSING_TEST_KEY'|Out-Null}catch{$rejected=$_.Exception.Message.StartsWith('Türkçe arayüz')}
if(-not $rejected){throw 'Missing catalog key was not rejected in Turkish.'}
'PASS every Turkish catalog format and Unicode probe'
