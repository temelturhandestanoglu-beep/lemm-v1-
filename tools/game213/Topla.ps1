# Windows PowerShell 5.1. The selected game and its own x86 host are the only log roots.
[CmdletBinding()]
param([string]$Masaustu, [ValidateSet('E','H')][string]$Kapat)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
# @IniTools@
Add-Type -AssemblyName System.IO.Compression.FileSystem
$utf=[Text.UTF8Encoding]::new($false)
$staging=Join-Path ([IO.Path]::GetTempPath()) ('Lemmy-'+[guid]::NewGuid().ToString('N'))
$notes=[Collections.Generic.List[string]]::new()
$record=Join-Path $PSScriptRoot 'Kurulum.json'
$ini=$null
$folder=$null
$code=0
$interactive=-not $Kapat
function Plain([string]$path) {
    return ([IO.File]::Exists($path) -and (([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) -eq 0))
}
function Folder([string]$path) {
    return ([IO.Directory]::Exists($path) -and (([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) -eq 0))
}
function Mask([string]$text) {
    if ($env:USERPROFILE) {
        foreach ($p in @($env:USERPROFILE,$env:USERPROFILE.Replace('\','\\'),$env:USERPROFILE.Replace('\','/'))) {
            $replacement=$p.Substring(0,$p.Length-([IO.Path]::GetFileName($env:USERPROFILE)).Length)+'USER'
            $text=$text -ireplace [regex]::Escape($p),$replacement
        }
    }
    return ($text -ireplace '(?i)([\\/]+(?:Users|Documents and Settings|Kullanıcılar)[\\/]+)[^\\/"\r\n\t]+','$1USER')
}
function Save-Text([string]$path,[string]$name) {
    if (-not (Plain $path)) { $notes.Add("Eksik dosya $name"); return }
    try {
        $to=Join-Path $staging $name
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
        $writer=[IO.StreamWriter]::new($to,$false,$utf)
        try {
            foreach ($line in [IO.File]::ReadLines($path)) { $writer.WriteLine((Mask $line)) }
        } finally { $writer.Dispose() }
    } catch { $notes.Add("Okunamadı $name") }
}
function Save-Dump([string]$path,[string]$name) {
    # Replace only the user component. Preserve every byte offset, including unaligned UTF-16LE.
    if (-not ('LemmyDump' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
public static class LemmyDump {
    static readonly Regex user = new Regex(@"(?i)[\\/]+(?:Users|Documents and Settings|Kullanıcılar)[\\/]+([^\\/\x00-\x1F""]{1,255})");
    static void Scrub(byte[] b, int len, Encoding enc, int step, int start) {
        int count = len - start;
        if(count<10) return;
        string text=enc.GetString(b,start,count-count%step);
        foreach(Match m in user.Matches(text)){
            Group g=m.Groups[1];
            for(int i=0;i<g.Length;i++){
                int p=start+step*(g.Index+i);
                b[p]=42;
                if(step==2)b[p+1]=0;
            }
        }
    }
    public static void Copy(string source,string dest) {
        using(var input=File.OpenRead(source))
        using(var output=File.Create(dest)){
            var data=new byte[1024*1024];
            int n=0;
            for(;;){
                int read=input.Read(data,n,data.Length-n);
                n+=read;
                int keep=read==0 ? 0 : Math.Min(2048,n);
                Scrub(data,n,Encoding.GetEncoding(28591),1,0);
                Scrub(data,n,Encoding.Unicode,2,0);
                Scrub(data,n,Encoding.Unicode,2,1);
                output.Write(data,0,n-keep);
                if(read==0)break;
                Array.Copy(data,n-keep,data,0,keep);
                n=keep;
            }
        }
    }
}
'@
    }
    [LemmyDump]::Copy($path,(Join-Path $staging $name))
}
try {
    [void][IO.Directory]::CreateDirectory($staging)
    if (-not $Masaustu) { $Masaustu=[Environment]::GetFolderPath('DesktopDirectory') }
    [void][IO.Directory]::CreateDirectory($Masaustu)
    $zip=Join-Path $Masaustu ('Lemmylevni-Test-Sonucu-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'.zip')
    if (Plain $record) {
        $r=[IO.File]::ReadAllText($record) | ConvertFrom-Json
        if ($r.version -ne '2.1.3' -or $r.arch -notin @('32','64') -or $r.exe -notmatch '^[a-z]:\\.*\.exe$' -or
            $r.id -notmatch '^T-[0-9]{21}-[a-f0-9]{8}$') { throw 'Kurulum kaydı geçersiz.' }
        $game=[IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($r.exe))
        $folder=if ($r.arch -eq '32') { Join-Path $game 'OptiScaler64' } else { $game }
        if ([Diagnostics.Process]::GetProcessesByName([IO.Path]::GetFileNameWithoutExtension($r.exe)).Length -or
            [Diagnostics.Process]::GetProcessesByName('OptiScalerDx9Host').Length) { throw 'Önce oyunu kapatın.' }
        Save-Text $record 'Kurulum.json'
        $history=Join-Path $game 'Lemmylevni-Test-Yedek'
        $journal=Join-Path $history $r.arch
        $entry=Join-Path $journal $r.id
        $valid=(Folder $game) -and (Folder $history) -and (Folder $journal) -and (Folder $entry) -and (Plain "$entry\active.tsv") -and (Plain "$entry\ok")
        if ($valid) { Save-Text "$entry\active.tsv" 'Kurulum.tsv' }
        if ((Folder $game) -and (Folder $folder)) {
            $ini=Join-Path $folder 'OptiScaler.ini'
            Save-Text $ini 'OptiScaler.ini'
        }
        $index=0
        $logs=0
        foreach ($dir in @(@($folder,$game) | Select-Object -Unique)) {
            if (-not (Folder $dir)) { continue }
            foreach ($file in (Get-ChildItem -LiteralPath $dir -File)) {
                if (-not (Plain $file.FullName)) { continue }
                if ($file.Name -match '^OptiScaler.*\.log(?:\.\d+)?$') {
                    $logs++
                    $name=if ($file.Name -ieq 'OptiScaler.log' -and $dir -eq $folder) { 'OptiScaler.log' } else { "Oturumlar\OptiScaler-$logs.log" }
                    Save-Text $file.FullName $name
                } elseif ($file.Name -match '^(CoDWaW|OptiScaler|Lemmy|dx9-host|dxgi-x86).*\.dmp$') {
                    $index++
                    try { Save-Dump $file.FullName "Cokme-$index.dmp" } catch { $notes.Add("Döküm okunamadı $index") }
                } elseif ($file.Name -match '^Lemmy(?:Test|Mark)[-_0-9]+(?:in|out)\.(png|jpg)$') {
                    $index++
                    [IO.File]::Copy($file.FullName,(Join-Path $staging "Isaret-$index.$($Matches[1])"))
                }
            }
        }
        # Windows Error Reporting may place only the game or this helper's own dumps here.
        if ($env:LOCALAPPDATA -and $valid) {
            $wer=Join-Path $env:LOCALAPPDATA 'CrashDumps'
            if (Folder $wer) {
                $installed=[IO.File]::GetLastWriteTimeUtc("$entry\ok")
                $names=@([IO.Path]::GetFileName($r.exe),'OptiScalerDx9Host.exe')
                foreach ($item in (Get-ChildItem -LiteralPath $wer -File -Filter '*.dmp' -ErrorAction SilentlyContinue)) {
                    if ($item.LastWriteTimeUtc -lt $installed -or -not (Plain $item.FullName)) { continue }
                    if ($item.Name -match '^(.+\.exe)(?:\.\d+)?\.dmp$' -and $Matches[1] -in $names) {
                        $index++
                        try { Save-Dump $item.FullName "Cokme-$index.dmp" } catch { $notes.Add("Döküm okunamadı $index") }
                    }
                }
            }
        }
        if (-not $logs) { $notes.Add('OptiScaler.log bulunamadı.') }
        if (-not $valid) { $ini=$null; $notes.Add('Etkin yedek kaydı bulunamadı. Ayarlar değiştirilmedi.') }
    } else { $notes.Add('Kurulum kaydı yok. Kurulumu yaptığınız klasördeki toplama dosyasını kullanın.') }
    foreach ($note in $notes) { Write-Host $note -ForegroundColor Yellow }
    [IO.File]::WriteAllLines((Join-Path $staging 'Toplama.txt'),$notes,$utf)
    [IO.Compression.ZipFile]::CreateFromDirectory($staging,$zip)
    Write-Host "Sonuç dosyası $zip" -ForegroundColor Green
    if ($interactive) {
        do { $answer=(Read-Host 'Test modu kapatılsın mı? (E/H)').Trim() } while ($answer -notin @('E','H'))
        $Kapat=$answer
    }
    if ($Kapat -eq 'E') {
        if ($ini -and (Plain $ini)) {
            $temp=Join-Path $folder ([guid]::NewGuid().ToString('N')+'.tmp')
            try {
                [IO.File]::Copy($ini,$temp)
                IniYaz $temp 'DlssNr' ([ordered]@{LemmyGameTest='false';LemmyPassiveSdr='false'})
                [IO.File]::Replace($temp,$ini,($temp+'.bak'))
                [IO.File]::Delete($temp+'.bak')
                Write-Host 'Test modu ve pasif ölçüm kapatıldı.'
            } finally { [IO.File]::Delete($temp) }
        } else { Write-Host 'Ayar dosyası bulunamadı. Değişiklik yapılmadı.' }
    }
} catch {
    $code=1
    Write-Host $_.Exception.Message -ForegroundColor Red
    if (-not $interactive) { Write-Host $_.ScriptStackTrace }
} finally {
    if ([IO.Directory]::Exists($staging)) { [IO.Directory]::Delete($staging,$true) }
}
if ($interactive) { [void](Read-Host 'Kapatmak için Enter') }
exit $code
