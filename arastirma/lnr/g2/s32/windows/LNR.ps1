#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Kontrol','Kur','Oyna','Test','Olc','Dogrula','GeriAl','Asil')]
    [string]$Action,
    [ValidateSet('easy','fence')] [string]$Level='easy',
    [ValidateSet('720','1080','1440')] [string]$Height='1440',
    [switch]$Offline
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem -or
    $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Windows AMD64 + 64-bit PowerShell required' }
$root=$PSScriptRoot
if ($root.Length -gt 96) { throw 'Use a shorter private folder, up to 96 characters' }
function Assert-Regular([string]$path) {
    $obj=Get-Item -Force -LiteralPath $path
    if ($obj.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw "Link rejected: $path"}
}
function Read-Hash([string]$path) {
    Assert-Regular $path
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
}
Assert-Regular $root
$pkg='@@PACKAGE@@'
$mp=Join-Path $root 'package.json'
if ((Read-Hash $mp) -ne $pkg) {throw 'Package hash mismatch'}
$meta=[Text.Encoding]::UTF8.GetString([IO.File]::ReadAllBytes($mp)) | ConvertFrom-Json
foreach($p in $meta.files.PSObject.Properties) {
    if ((Read-Hash (Join-Path $root $p.Name)) -ne $p.Value) {throw "Checksum mismatch: $($p.Name)"}
}
$local=Join-Path $root 'local'
[void][IO.Directory]::CreateDirectory($local)
Assert-Regular $local
$lockPath=Join-Path $local 'launcher.lock'
if (Test-Path -LiteralPath $lockPath) {Assert-Regular $lockPath}
$gate=[IO.File]::Open($lockPath,'OpenOrCreate','ReadWrite','None')
try {
    $pack=Join-Path $local 'python314.zip'
    $py=Join-Path $local 'python314'
    $hash='cda80a9b1e75c0f1b4f9872ca1b417f0d19bce32facc811aea9180e70fad5fb9'
    if (-not (Test-Path -LiteralPath $pack)) {
        if ($Offline) {throw 'Missing offline CPython archive'}
        $uri='https://www.python.org/ftp/python/3.14.4/python-3.14.4-embed-amd64.zip'
        $temp=Join-Path $local ([IO.Path]::GetRandomFileName())
        [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri $uri -OutFile $temp
        if ((Read-Hash $temp) -ne $hash) {throw 'Downloaded CPython hash mismatch'}
        [IO.File]::Move($temp,$pack)
    }
    if ((Read-Hash $pack) -ne $hash) {throw 'CPython archive mismatch'}
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    if (-not (Test-Path -LiteralPath $py)) {
        [IO.Compression.ZipFile]::ExtractToDirectory($pack,$py)
    }
    Assert-Regular $py
    $archive=[IO.Compression.ZipFile]::OpenRead($pack)
    try {
        if (@(Get-ChildItem -Force -LiteralPath $py).Count -ne $archive.Entries.Count) {
            throw 'Unexpected CPython file count'
        }
        foreach($entry in $archive.Entries) {
            $reader=$entry.Open()
            try {$sum=(Get-FileHash -InputStream $reader -Algorithm SHA256).Hash.ToLowerInvariant()}
            finally {$reader.Dispose()}
            if ((Read-Hash (Join-Path $py $entry.FullName)) -ne $sum) {throw 'CPython component mismatch'}
        }
    } finally {$archive.Dispose()}
    $command=Join-Path $py 'python.exe'
    $extra=@()
    if ($Offline) {$extra+='--offline'}
    & $command -I -B -X utf8 (Join-Path $root 'win.py') ($Action.ToLowerInvariant()) --package $pkg --level $Level --height $Height @extra
    if ($LASTEXITCODE -ne 0) {throw "LNR action failed ($LASTEXITCODE)"}
} finally {$gate.Dispose()}
