# Tek Türkçe metin kaynağı. Teknik anahtarlar ve API sembolleri çevrilmez.
$script:L11TurkishCatalog=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'tr-TR.json') -Raw -Encoding UTF8|ConvertFrom-Json
function L11-T([string]$Key,[object[]]$Values=@()){
 $entry=$script:L11TurkishCatalog.PSObject.Properties[$Key]
 if(-not $entry -or $entry.Value -isnot [string]){throw 'Türkçe arayüz metni bulunamadı. Paket dil dosyası eksik veya bozuk.'}
 if(-not $Values.Count){return [string]$entry.Value}
 try{return [string]::Format([Globalization.CultureInfo]::GetCultureInfo('tr-TR'),[string]$entry.Value,$Values)}catch{throw 'Türkçe arayüz metninin yer tutucuları geçersiz. Paket dil dosyasını doğrulayın.'}
}
