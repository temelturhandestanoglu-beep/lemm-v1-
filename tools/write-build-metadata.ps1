# Generate native MSBuild resource metadata from this repository or source archive.
# Keep this separate from write-amd-graphics-source-id.ps1: its log content-hash
# contract and generated-file exclusions are unchanged.
param(
    [Parameter(Mandatory=$true)][string]$RepositoryDirectory,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
$ErrorActionPreference='Stop'
$repository=(Resolve-Path -LiteralPath $RepositoryDirectory).Path
$revision=''
if(Test-Path -LiteralPath (Join-Path $repository '.git')){
    $git=Get-Command git -ErrorAction SilentlyContinue
    if($git){
        try{
            $candidate=& $git.Source -C $repository rev-parse --verify HEAD 2>$null
            if($LASTEXITCODE -eq 0){$revision=([string]$candidate).Trim()}
        }catch{$revision=''}
    }
}else{
    # Never inherit an unrelated parent checkout's HEAD for an extracted archive.
    $marker=Join-Path $repository 'SOURCE_REVISION.txt'
    if(Test-Path -LiteralPath $marker -PathType Leaf){$revision=[IO.File]::ReadAllText($marker).Trim()}
}
if($revision -cnotmatch '^[0-9a-f]{40}$'){
    throw 'A valid repository HEAD or source-archive SOURCE_REVISION.txt is required.'
}
# Validate identity before creating directories or changing any prior headers.
$output=[IO.Path]::GetFullPath($OutputDirectory)
[IO.Directory]::CreateDirectory($output)|Out-Null
function Write-BuildHeader([string]$Path,[string]$Value){
    for($attempt=0;$attempt -lt 30;$attempt++){
        try{
            [IO.File]::WriteAllText($Path,$Value+[Environment]::NewLine,[Text.Encoding]::ASCII)
            return
        }catch [IO.IOException]{
            if($attempt -eq 29){throw}
            Start-Sleep -Milliseconds 100
        }
    }
}
$date=[DateTime]::UtcNow.ToString('yyyyMMdd_HHmmss',[Globalization.CultureInfo]::InvariantCulture)
Write-BuildHeader (Join-Path $output 'resource_build_date.h') ('#define VER_BUILD_DATE "'+$date+'"')
Write-BuildHeader (Join-Path $output 'resource_build_revision.h') ('#define OPTI_SOURCE_REVISION "'+$revision+'"')
Write-BuildHeader (Join-Path $output 'resource_build_commit.h') ('#define VER_BUILD_COMMIT "'+$revision.Substring(0,12)+'"')
