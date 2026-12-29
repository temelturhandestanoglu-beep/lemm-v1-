# Test-side Windows PowerShell 5.1 observer. No monitoring code in the product.
function Write-Dx9Event([string]$Name, [hashtable]$Data, [datetime]$At = [datetime]::UtcNow) {
    $row = [ordered]@{utc=$At.ToUniversalTime().ToString('o'); mode=$case; event=$Name; data=$Data}
    $json = $row | ConvertTo-Json -Depth 3 -Compress
    [IO.File]::AppendAllText($timeline, $json + [Environment]::NewLine)
    Write-Host $json
}

function Get-Dx9Child($Client, [string]$Exe, [int]$LimitMs = 60000) {
    # Pin a handle while the client is running, before any PID can be recycled.
    # bridge.h Host::Start passes a session-specific pipe and game PID.
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $filter = "ParentProcessId=$($Client.Id) AND Name='OptiScalerDx9Host.exe'"
    $prefix = [regex]::Escape('"' + $Exe + '" "\\.\pipe\opti-dx9-x86-' + $Client.Id + '-')
    while ($timer.ElapsedMilliseconds -lt $LimitMs -and !$Client.HasExited) {
        $children = @(Get-CimInstance Win32_Process -Filter $filter -OperationTimeoutSec 3)
        if ($children.Count) {
            $child = $children[0]
            if ($children.Count -ne 1 -or $child.ExecutablePath -ne $Exe -or
                $child.CommandLine -notmatch "^${prefix}\d+`" $($Client.Id)$") { throw 'DX9 child ownership mismatch' }
            $process = [Diagnostics.Process]::GetProcessById($child.ProcessId)
            [void]$process.Handle
            if ($process.StartTime -lt $Client.StartTime -or $process.HasExited -or $Client.HasExited) {
                $process.Dispose()
                throw 'DX9 child lifetime mismatch'
            }
            return $process
        }
        [void]$Client.WaitForExit(100)
    }
    throw 'DX9 helper not observed during client lifetime'
}

function Wait-Dx9Child([Diagnostics.Process]$Child, [int]$LimitMs = 10000) {
    if (!$Child.WaitForExit($LimitMs)) {
        $Child.Refresh()
        Write-Dx9Event 'helper-timeout' @{pid=$Child.Id; limit_ms=$LimitMs; handles=$Child.HandleCount;
            threads=$Child.Threads.Count; private_bytes=$Child.PrivateMemorySize64}
        throw 'DX9 helper timeout'
    }
    if ($null -eq $Child.ExitCode) { throw 'DX9 missing helper exit status' }
}

function Read-Dx9Record([string]$Path, [int]$LimitMs = 5000) {
    # One snapshot after both exits. Retry only I/O failures, never bad content.
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $attempt = 0
    $delay = 10
    while ($true) {
        $attempt++
        try {
            $stream = [IO.File]::Open($Path, 'Open', 'Read', 'None')
            try {
                $reader = [IO.StreamReader]::new($stream)
                try { $raw = $reader.ReadToEnd() } finally { $reader.Dispose() }
            } finally { $stream.Dispose() }
            break
        } catch [IO.IOException] {
            if ($attempt -eq 1) {
                Write-Dx9Event 'log-unavailable' @{file=[IO.Path]::GetFileName($Path); hresult=$_.Exception.HResult}
            }
            $left = $LimitMs - $timer.ElapsedMilliseconds
            if ($left -le 0) { throw "DX9 log timeout: $([IO.Path]::GetFileName($Path))" }
            [Threading.Thread]::Sleep([Math]::Min([int]$left, $delay))
            $delay = [Math]::Min(200, $delay * 2)
        }
    }
    Write-Dx9Event 'log-readable' @{file=[IO.Path]::GetFileName($Path); attempts=$attempt; elapsed_ms=$timer.ElapsedMilliseconds}
    if (!$raw.EndsWith("`n") -or $raw.Contains([char]0)) { throw 'DX9 incomplete line' }
    $lines = $raw.Substring(0,$raw.Length-1) -split '\r?\n'
    foreach ($line in $lines) {
        $clean = $line.TrimEnd("`r")
        if (!$clean) { throw 'DX9 empty line' }
        $clean
    }
}

function Confirm-Dx9Record([string[]]$Client, [string[]]$Proxy, [string[]]$Helper,
                          [int]$GameId, [int]$HelperId, [int]$GameExit, [int]$HelperExit,
                          [string]$Mode, [int]$Rounds, [int]$Frames, [bool]$NoFg) {
    if ($GameExit -ne 0) { throw "DX9 client exit $GameExit" }
    $stages = 9 * $Rounds
    $total = $stages * $Frames
    $ex = [int]($Mode -eq 'ex')
    if ($Client.Count -ne ($stages + 4) -or
        $Client[0] -notmatch "^DX9 pid=$GameId ex=$ex ready=(\d+) native_startup=\d+$") { throw 'DX9 client identity or length' }
    $ready = [int]$Matches[1]
    $acks = $total + $ready + $ex
    if ($ready -lt 2 -or $Client[-3] -notmatch "^DX9 drained=$acks utc_filetime=(\d+)$") { throw 'DX9 incomplete drain' }
    $last = [datetime]::FromFileTimeUtc([long]$Matches[1])
    if ($Client[-2] -notmatch "^PASS DX9 bridge stages=$stages frames=$total native_after_startup=0 host_starts=1 present_us max=\d+ p95=\d+ p99=\d+ above_33\.3ms=\d+ above_50ms=\d+ above_100ms=\d+$") {
        throw 'DX9 missing or incomplete client result'
    }
    if ($Client[-1] -notmatch '^DX9 shutdown utc_filetime=(\d+)$') { throw 'DX9 missing shutdown' }
    $shutdown = [datetime]::FromFileTimeUtc([long]$Matches[1])
    if ($shutdown -lt $last) { throw 'DX9 event order' }
    if (($Proxy + $Helper) -notmatch '^\d\d:\d\d:\d\d\.\d{3} .+$') { throw 'DX9 malformed log' }
    if (($Proxy + $Helper) -match 'host lost|ResizeBuffers failed|: refused|device lost|no valid answer') { throw 'DX9 bridge failed' }
    $identity = @($Helper -match ' host \d+ for game ')
    if ($identity.Count -ne 1 -or $Helper[0] -notmatch " host $HelperId for game $GameId, OptiScaler\.dll loaded$") {
        throw 'DX9 wrong host identity'
    }
    if (@($Proxy -match ' first frame presented by the host$').Count -ne 1 -or
        @($Helper -match " device ready for window [0-9a-f]+ of pid $GameId$").Count -ne 1) { throw 'DX9 first connection' }

    $present = @($Helper -match ' frame \d+ presented ')
    if ($present.Count -ne (1 + [math]::Floor($acks / 600))) { throw 'DX9 incomplete Present count' }
    for ($i = 0; $i -lt $present.Count; $i++) {
        $num = [math]::Max(1, 600 * $i)
        if ($present[$i] -notmatch " frame $num presented \($num so far\) at interval 0, Present 00000000, menu \d+, frame generation (\d+)$" -or
            ($NoFg -and $Matches[1] -ne '0')) { throw 'DX9 Present status' }
    }

    $posted = @($Proxy -match ' stage ')
    $built = @($Helper -match ' stage ')
    if ($posted.Count -ne $stages -or $built.Count -ne $stages) { throw 'DX9 unexpected surface generations' }
    for ($i = 0; $i -lt $stages; $i++) {
        $id = $i + 1
        if ($posted[$i] -notmatch " stage ${id}: (\d+x\d+) D3D9 format (21|22) through (shared memory|a shared texture): ready$") { throw 'DX9 proxy order' }
        $dims = $Matches[1]
        $format = $Matches[2]
        $transport = $Matches[3]
        if (!$ex -and $transport -ne 'shared memory') { throw 'DX9 wrong CoD2 transport' }
        if ($built[$i] -notmatch " stage ${id}: $dims format 87 through $transport$") { throw 'DX9 unmatched host generation' }
        $wire = if ($transport -eq 'shared memory') { 2 } else { 1 }
        if ($Client[$id] -notmatch "^DX9 generation=$id size=$dims format=$format transport=$wire reset_us=\d+ input_gap_us=\d+ first_ack_us=\d+ frames=$Frames fg_flagged=(\d+)$" -or
            ($NoFg -and $Matches[1] -ne '0')) { throw 'DX9 unmatched client generation' }
    }
    if ($ex -and !($posted -match 'a shared texture')) {
        Write-Host 'D3D9Ex used the memory fallback. No shared texture result on this adapter.'
    }

    # bridge.h starts a kill-on-close job, not a Quit exchange. Complete frame
    # evidence and OS exit are mandatory. Never infer an orderly Quit from PASS.
    $end = @($Helper -match ' host leaving ')
    $pipe = @($Helper -match ' pipe closed or malformed request; leaving$')
    if ($end.Count -gt 1 -or ($end.Count -and $Helper[-1] -notmatch " host leaving with $HelperExit after $acks frames$") -or
        $pipe.Count -gt 1 -or ($pipe.Count -and !$end.Count)) { throw 'DX9 incomplete host trailer' }
    if ($HelperExit -ne 0) { throw "DX9 helper exit $HelperExit" }
    if (!$end.Count -and $Helper[-1] -notin @($present[-1], $built[-1])) { throw 'DX9 incomplete host record' }
    [pscustomobject]@{last=$last; shutdown=$shutdown; acks=$acks; trailer=$end.Count; generations=$stages; samples=$present.Count}
}
