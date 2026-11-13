param([string]$Directory=$PSScriptRoot)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
try {
    $directoryPath=[IO.Path]::GetFullPath($Directory)
    $manifest=Get-Content -LiteralPath (Join-Path $directoryPath 'parcalar.json') -Raw | ConvertFrom-Json
    if($manifest.schema -ne 1 -or -not $manifest.parts -or $manifest.parts.Count -gt 100) { throw 'Geçersiz parça listesi.' }
    $names=@{}
    foreach($entry in @($manifest)+@($manifest.parts)) {
        if(-not $entry.name -or [IO.Path]::GetFileName($entry.name) -cne $entry.name -or $entry.name -match '[\\/:]' -or $entry.name -in @('.','..') -or $entry.sha256 -notmatch '^[0-9a-f]{64}$' -or [long]$entry.bytes -le 0) {throw 'Geçersiz dosya bilgisi.'}
        if($names.ContainsKey($entry.name)){throw 'Yinelenen dosya adı.'}
        $names[$entry.name]=$true
    }
    $output=Join-Path $directoryPath $manifest.name
    if(Test-Path -LiteralPath $output) {
        if((Get-Item -LiteralPath $output).Length -eq [long]$manifest.bytes -and (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash -ieq $manifest.sha256) {
            Write-Output ('Tam paket zaten doğrulanmış: '+$output);exit 0
        }
        throw 'Aynı adda farklı bir dosya var. Dosyayı başka bir yere taşıyıp tekrar deneyin.'
    }
    $sum=[long]0
    foreach($part in $manifest.parts) {
        $path=Join-Path $directoryPath $part.name
        if(-not (Test-Path -LiteralPath $path -PathType Leaf)){throw ('Eksik parça: '+$part.name)}
        if((Get-Item -LiteralPath $path).Length -ne [long]$part.bytes -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ine $part.sha256){throw ('Parçanın boyutu veya SHA-256 özeti uyuşmuyor: '+$part.name)}
        $sum += [long]$part.bytes
    }
    if($sum -ne [long]$manifest.bytes){throw 'Toplam parça boyutu uyuşmuyor.'}
    $temporary=Join-Path $directoryPath ([IO.Path]::GetRandomFileName()+'.joining')
    try {
        $target=[IO.File]::Open($temporary,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try {
            foreach($part in $manifest.parts) {
                $partStream=[IO.File]::OpenRead((Join-Path $directoryPath $part.name))
                try {$partStream.CopyTo($target)} finally {$partStream.Dispose()}
            }
        } finally {$target.Dispose()}
        if((Get-Item -LiteralPath $temporary).Length -ne [long]$manifest.bytes -or (Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash -ine $manifest.sha256){throw 'Birleştirilen paketin boyutu veya SHA-256 özeti uyuşmuyor.'}
        [IO.File]::Move($temporary,$output)
    } finally {if($temporary -and (Test-Path -LiteralPath $temporary)){Remove-Item -LiteralPath $temporary}}
    Write-Output ('Doğrulandı ve birleştirildi: '+$output)
    exit 0
} catch {
    Write-Output ('Birleştirme durdu: '+$_.Exception.Message)
    exit 1
}
