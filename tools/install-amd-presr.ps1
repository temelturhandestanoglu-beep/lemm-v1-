# Install the Mochizuki Vulkan runtime. Preserve existing INI settings on upgrade.
[CmdletBinding()]
param(
    # Empty = open a folder picker (double-click KUR.bat).
    [string]$GameDir = '',
    # dinput8 is NOT a valid proxy for this OptiScaler build (no DirectInput8Create export).
    [ValidateSet('dxgi.dll','winmm.dll','d3d12.dll','winhttp.dll','wininet.dll','dbghelp.dll')]
    [string]$Proxy = 'dxgi.dll',
    [string]$Root,
    [ValidateSet('off','mochizuki')][string]$Backend,
    [string]$NvngxDlssg,
    [string]$NvngxDlss,
    [switch]$NonInteractive,
    # KUR.bat owns the final pause; keep all folder/proxy/confirmation prompts.
    [switch]$NoPause
)
$ErrorActionPreference = 'Stop'

function Pause-Exit([int]$code) {
    if (-not $NonInteractive -and -not $NoPause) {
        Write-Host ''
        Write-Host 'Press any key to exit...'
        [void][Console]::ReadKey($true)
    }
    exit $code
}

$undo = [Collections.Stack]::new()
function Fail([string]$msg) {
    # Restore this invocation only. Never remove a replacement made by another program.
    while ($undo.Count) {
        $item = $undo.Pop()
        try {
            Assert-InstallPath $item.Path
            if ($item.Previous) { Assert-InstallPath $item.Previous }
            if ($item.Hash -and (Get-Sha256 $item.Path) -ne $item.Hash) { throw 'File changed during setup' }
            if (!$item.Previous) { [IO.File]::Delete($item.Path) }
            elseif (!$item.Hash) { [IO.File]::Move($item.Previous, $item.Path) }
            else { [IO.File]::Replace($item.Previous, $item.Path, [System.Management.Automation.Language.NullString]::Value) }
        } catch {
            Write-Host "Restore failed: $($item.Path) (backup: $($item.Previous)) $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }

    Write-Host "ERROR: $msg" -ForegroundColor Red
    Write-Host ''
    Write-Host 'Install FAILED.' -ForegroundColor Red
    Pause-Exit 1
}

trap { Fail ("Unexpected install error: " + $_.Exception.Message) }

# $Root must not be a param default of $PSScriptRoot: when invoked via powershell -File,
# $PSScriptRoot is not yet assigned during parameter binding (assigned inside script body).
# KUR.bat uses -File.
if ((Split-Path -Leaf $PSScriptRoot) -eq 'kurulum' -and (-not $Root -or -not $GameDir -or -not $NonInteractive)) {
    Fail 'KUR.bat içindeki Kur / güncelle seçeneğini kullanın.'
}
if (-not $Root) { $Root = $PSScriptRoot }

# Package layout: everything is in the package root (matching upstream OptiScaler packages).
# Early packages placed DLLs under release\, check there as a fallback.
$release = $Root
if (!(Test-Path -LiteralPath (Join-Path $release 'OptiScaler.dll')) -and
    (Test-Path -LiteralPath (Join-Path $Root 'release\OptiScaler.dll'))) {
    $release = Join-Path $Root 'release'
}

# Do not use Get-FileHash: it belongs to Microsoft.PowerShell.Utility and relies on module autoloading.
# When PSModulePath points to PowerShell 7 module directories (e.g. launched from pwsh
# or in CI within shell: pwsh invoking powershell -File), the 5.1 child process cannot load it
# and throws CommandNotFoundException. KUR.bat via cmd takes this exact path.
# Compute SHA256 using .NET directly without module dependencies.
function Get-Sha256([string]$path) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $fs = [IO.File]::OpenRead($path)
        try { return ([BitConverter]::ToString($sha.ComputeHash($fs))).Replace('-', '') }
        finally { $fs.Dispose() }
    } finally { $sha.Dispose() }
}

function Test-OptiProxy([string]$path) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { return $false }
    try {
        $vi = (Get-Item -LiteralPath $path).VersionInfo
        return ($vi.ProductName -eq 'OptiScaler' -or $vi.FileDescription -eq 'OptiScaler')
    } catch { return $false }
}

function Ask-Choice([string]$title, [string[]]$options) {
    Write-Host ''
    Write-Host $title -ForegroundColor Yellow
    for ($i = 0; $i -lt $options.Count; $i++) {
        Write-Host ("  [{0}] {1}" -f ($i + 1), $options[$i])
    }
    do {
        $ans = Read-Host 'Enter number'
        $n = 0
        if ([int]::TryParse($ans, [ref]$n) -and $n -ge 1 -and $n -le $options.Count) { return $n }
        Write-Host 'Invalid choice.'
    } while ($true)
}

function Ask-GameFolder {
    # IFileDialog + FOS_PICKFOLDERS: address bar works. A parentless console
    # dialog often shows an empty nav pane unless it has an owner window.
    try {
        Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @"
using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public static class AmdFolderPick {
    [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class FileOpenDialogRCW { }
    [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IFileDialog {
        [PreserveSig] int Show(IntPtr parent);
        void SetFileTypes(uint count, IntPtr filters);
        void SetFileTypeIndex(uint index);
        void GetFileTypeIndex(out uint index);
        void Advise(IntPtr sink, out uint cookie);
        void Unadvise(uint cookie);
        void SetOptions(uint options);
        void GetOptions(out uint options);
        void SetDefaultFolder(IntPtr folder);
        void SetFolder(IntPtr folder);
        void GetFolder(out IntPtr folder);
        void GetCurrentSelection(out IntPtr item);
        void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string name);
        void GetFileName(out IntPtr name);
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string title);
        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
        void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string label);
        void GetResult(out IntPtr item);
        void AddPlace(IntPtr item, int order);
        void SetDefaultExtension([MarshalAs(UnmanagedType.LPWStr)] string ext);
        void Close(int hr);
        void SetClientGuid(ref Guid guid);
        void ClearClientData();
        void SetFilter(IntPtr filter);
        void GetResults(out IntPtr items);
        void GetSelectedItems(out IntPtr items);
    }
    [ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItem {
        void BindToHandler(IntPtr bc, ref Guid bh, ref Guid riid, out IntPtr ppv);
        void GetParent(out IntPtr ppsi);
        void GetDisplayName(uint sigdnName, out IntPtr ppszName);
        void GetAttributes(uint sfgaoMask, out uint psfgaoAttribs);
        void Compare(IntPtr psi, uint hint, out int piOrder);
    }
    const uint FOS_PICKFOLDERS = 0x20;
    const uint FOS_FORCEFILESYSTEM = 0x40000;
    const uint FOS_NOCHANGEDIR = 0x8;
    const uint SIGDN_FILESYSPATH = 0x80058000;
    const uint SIGDN_NORMALDISPLAY = 0;
    static readonly Guid IID_IShellItem = new Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe");
    // This PC / My Computer — populates the left navigation tree.
    const string ThisPcParsingName = "::{20D04FE0-3AEA-1069-A2D8-08002B30309D}";
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = true)]
    static extern int SHCreateItemFromParsingName(
        [MarshalAs(UnmanagedType.LPWStr)] string path,
        IntPtr pbc, ref Guid riid, out IntPtr ppv);
    static IntPtr ItemFromParsingName(string path) {
        Guid iid = IID_IShellItem;
        IntPtr item;
        int hr = SHCreateItemFromParsingName(path, IntPtr.Zero, ref iid, out item);
        return hr == 0 ? item : IntPtr.Zero;
    }
    public static string PickFolder(string title) {
        var dlg = (IFileDialog)new FileOpenDialogRCW();
        uint opts;
        dlg.GetOptions(out opts);
        // Do NOT set FOS_FORCEFILESYSTEM: it can leave the left nav tree empty
        // for a parentless console host. FOS_PICKFOLDERS is enough.
        dlg.SetOptions(opts | FOS_PICKFOLDERS | FOS_NOCHANGEDIR);
        if (!string.IsNullOrEmpty(title)) dlg.SetTitle(title);
        // Parentless IFileDialog often shows a blank nav pane. A tiny hidden
        // owner window gives the shell a host to hang the tree on.
        IntPtr owner = IntPtr.Zero;
        try {
            var form = new Form {
                ShowInTaskbar = false,
                WindowState = FormWindowState.Minimized,
                StartPosition = FormStartPosition.Manual,
                Location = new Point(-32000, -32000),
                Size = new Size(1, 1)
            };
            form.Show();
            form.Hide();
            owner = form.Handle;
        } catch { owner = IntPtr.Zero; }
        IntPtr thisPc = ItemFromParsingName(ThisPcParsingName);
        if (thisPc != IntPtr.Zero) {
            try { dlg.SetDefaultFolder(thisPc); } catch { }
            try { dlg.SetFolder(thisPc); } catch { }
            Marshal.Release(thisPc);
        }
        int hr = dlg.Show(owner);
        if (owner != IntPtr.Zero) {
            try {
                var form = Control.FromHandle(owner) as Form;
                if (form != null) form.Dispose();
            } catch { }
        }
        if (hr != 0) return null;
        IntPtr result;
        dlg.GetResult(out result);
        var isi = (IShellItem)Marshal.GetObjectForIUnknown(result);
        IntPtr pathPtr;
        isi.GetDisplayName(SIGDN_FILESYSPATH, out pathPtr);
        string path = Marshal.PtrToStringUni(pathPtr);
        Marshal.FreeCoTaskMem(pathPtr);
        Marshal.Release(result);
        return path;
    }
}
"@ -ErrorAction Stop
        $picked = [AmdFolderPick]::PickFolder('Select the game folder that contains the game .exe')
        if ($picked) { return $picked }
        return $null
    } catch {
        Add-Type -AssemblyName System.Windows.Forms
        $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
        $dlg.Description = 'Select the game folder that contains the game .exe'
        $dlg.ShowNewFolderButton = $false
        if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dlg.SelectedPath }
        return $null
    }
}

# Double-click KUR.bat: no path argument → open a folder picker.
if ([string]::IsNullOrWhiteSpace($GameDir)) {
    if ($NonInteractive) { Fail 'GameDir is required in -NonInteractive mode.' }
    Write-Host 'Pick the game folder (the one with the game .exe)…' -ForegroundColor Yellow
    $GameDir = Ask-GameFolder
    if ([string]::IsNullOrWhiteSpace($GameDir)) {
        Write-Host 'Cancelled — no folder selected.'
        Pause-Exit 0
    }
}

# Interactive proxy pick (like older 1.7.x installers). dinput8 is invalid for this build.
if (-not $NonInteractive -and -not $PSBoundParameters.ContainsKey('Proxy')) {
    $proxyOptions = @(
        'dxgi.dll (default; if the game fails to start, try winmm.dll)',
        'winmm.dll (recommended by some games)',
        'd3d12.dll',
        'winhttp.dll',
        'wininet.dll',
        'dbghelp.dll'
    )
    $pi = Ask-Choice 'Which proxy DLL should OptiScaler install as?' $proxyOptions
    $Proxy = ($proxyOptions[$pi - 1] -split '\s+')[0]
    Write-Host "Selected proxy: $Proxy"
}

if (!(Test-Path -LiteralPath $GameDir -PathType Container)) {
    Fail "Game folder not found: $GameDir"
}
$game = (Resolve-Path -LiteralPath $GameDir).Path
if (Test-Path -LiteralPath (Join-Path $game 'OptiScaler64\Lemmylevni-kurulum.txt')) {
    Fail '32 bit kurulum kaydı bulunan klasöre 64 bit kurulum yapılamaz.'
}


function Assert-InstallPath([string]$path) {
    $baseDir = [IO.Path]::GetFullPath($game).TrimEnd('\','/')
    $current = [IO.Path]::GetFullPath($path)
    if (!$current.StartsWith($baseDir + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Outside game directory: $path"
    }
    while ($current) {
        try {
            if ([IO.File]::GetAttributes($current) -band [IO.FileAttributes]::ReparsePoint) {
                throw "Linked destination: $current"
            }
        } catch [IO.FileNotFoundException] {
            # A new file is valid, but we must still check its parent.
        } catch [IO.DirectoryNotFoundException] {
            # Newly installed subdirectories do not exist yet.
        }
        if ($current.TrimEnd('\','/') -ieq $baseDir) { return }
        $current = [IO.Path]::GetDirectoryName($current)
    }
    throw "Invalid destination: $path"
}
foreach ($item in @('dlssnr-amd','OptiScaler','openfg','opensr','OptiScaler.ini','amd-presr-install.txt',
                     'Mochizuki-install.sha256','MochizukiNrRuntime.dll','Lemmylevni-nvngx.sha256',$Proxy)) {
    Assert-InstallPath (Join-Path $game $item)
}

# Store packages: WindowsApps is not a writable install target (ACL / TrustedInstaller).
if ($game -match '(?i)\\WindowsApps\\') {
    Fail @"
Refusing to install into WindowsApps:
  $game

That path is not a reliable write target.
Pick the writable game folder (the one that contains the game .exe and accepts file copies).
"@
}

$probe = Join-Path $game ('.write-probe-' + [guid]::NewGuid().ToString('N') + '.tmp')
try {
    [IO.File]::WriteAllText($probe, 'ok')
    Remove-Item -LiteralPath $probe -Force
} catch {
    Fail "Cannot write to $game ($($_.Exception.Message)). Pick a writable folder next to the game .exe."
}

# The game must be closed: it holds dxgi/pass/weights while running.
function Test-FileLocked([string]$path) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { return $false }
    try {
        $fs = [IO.File]::Open($path, 'Open', 'ReadWrite', 'None')
        $fs.Close()
        return $false
    } catch [System.IO.IOException] { return $true }
    catch { return $true }
}

$locked = @()
foreach ($name in @($Proxy, 'MochizukiNrRuntime.dll', 'OptiScaler.ini', 'Mochizuki-install.sha256', 'amd-presr-install.txt')) {
    $p = Join-Path $game $name
    if ((Test-Path -LiteralPath $p -PathType Container) -or (Test-FileLocked $p)) { $locked += $name }
}
if ($locked.Count -gt 0) {
    Fail @"
An installation file is locked or unavailable:
  $($locked -join ', ')

Close the game completely, then run KUR.bat again.
"@
}
# Also flag a live process whose image lives in the game folder.
$gameExes = @(Get-ChildItem -LiteralPath $game -Filter '*.exe' -File -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)
if ($gameExes.Count -gt 0) {
    $running = Get-Process -ErrorAction SilentlyContinue | Where-Object {
        $n = "$($_.ProcessName).exe"
        ($gameExes -contains $n)
    }
    if ($running) {
        $names = ($running | ForEach-Object { "$($_.ProcessName).exe (PID $($_.Id))" }) -join ', '
        Fail @"
A game process is still running:
  $names

Close the game completely, then run KUR.bat again.
"@
    }
}

if (!(Test-Path -LiteralPath (Join-Path $release 'OptiScaler.dll'))) {
    Fail @"
Missing OptiScaler.dll.
Looked in:
  $release\OptiScaler.dll
  $Root\release\OptiScaler.dll

Run KUR.bat from the folder you unzipped the package into, so that
OptiScaler.dll sits next to KUR.bat.
"@
}

function Confirm-Continue([string]$title) {
    if ($NonInteractive) { Fail $title }
    $choice = Ask-Choice $title @('Cancel and exit', 'Continue anyway')
    if ($choice -eq 1) { Write-Host 'Cancelled.'; Pause-Exit 0 }
}

$activeBackend = 'mochizuki'
foreach ($item in @('MochizukiNrRuntime.dll','dlssnr-amd','OptiScaler.ini')) {
    if (-not (Test-Path -LiteralPath (Join-Path $release $item))) { Fail "Missing $item" }
}
$nrCopies = @()
if ((Split-Path -Leaf $PSScriptRoot) -eq 'kurulum') {
    $nrCopies = @(& (Join-Path $PSScriptRoot 'NrCopies.ps1') -PackageRoot $release)
}
$oldIni = Join-Path $game 'OptiScaler.ini'
$existingIni = Test-Path -LiteralPath $oldIni -PathType Leaf
$iniOwned = -not $existingIni
$priorMark = Join-Path $game 'amd-presr-install.txt'
$priorProxy = $priorHash = $null
$legacyRecord = $false
if (Test-Path -LiteralPath $priorMark -PathType Leaf) {
    $prior = [IO.File]::ReadAllLines($priorMark)
    if ($prior -contains 'project=OptiScaler AMD pre-SR') {
        $legacyRecord = !($prior -like 'architecture=*') -and !($prior -like 'proxy_sha256=*')
        foreach ($line in $prior) {
            if ($line -match '^proxy=(.+)$') { $priorProxy = $Matches[1] }
            if ($line -match '^proxy_sha256=([0-9a-f]{64})$') { $priorHash = $Matches[1] }
            if ($existingIni -and $line -match '^ini_sha256=([0-9a-f]{64})$') {
                $iniOwned = ($prior -contains 'ini=created') -and ((Get-Sha256 $oldIni) -eq $Matches[1])
            }
        }
    }
}
if ($existingIni) {
    $inNr = $false
    foreach ($line in [IO.File]::ReadAllLines($oldIni)) {
        if ($line -match '^\s*\[([^\]]+)\]') { $inNr = $Matches[1] -eq 'DlssNr' }
        if ($inNr -and $line -match '^\s*NrBackend\s*=\s*(off|none)\s*(?:[;#].*)?$') {
            $activeBackend = 'off'
        }
    }
}

if ($Backend) { $activeBackend = $Backend }
$proxyPin = Get-Sha256 (Join-Path $release 'OptiScaler.dll')
$proxyOwned = $true
$proxies = @(
    'dxgi.dll','winmm.dll','d3d12.dll','version.dll',
    'winhttp.dll','wininet.dll','dbghelp.dll','dinput8.dll'
)
$found = @()
foreach ($name in $proxies) {
    $p = Join-Path $game $name
    if (Test-Path -LiteralPath $p -PathType Leaf) {
        $item = Get-Item -LiteralPath $p
        $found += [pscustomobject]@{
            Name = $name
            Path = $p
            Size = $item.Length
            IsOptiScaler = (Test-OptiProxy $p)
        }
    }
}

Write-Host ''
Write-Host "Game folder: $game"
Write-Host "Proxy:       $Proxy   (OptiScaler.dll installed under this name)"
Write-Host "NR backend: $activeBackend"
if ($found.Count -eq 0) {
    Write-Host 'No common injection DLLs found in the game folder.' -ForegroundColor Green
} else {
    Write-Host 'Existing injection-related DLLs:' -ForegroundColor Yellow
    foreach ($f in $found) {
        $tag = if ($f.IsOptiScaler) { ' [OptiScaler]' } else { '' }
        Write-Host ("  - {0}  ({1} bytes){2}" -f $f.Name, $f.Size, $tag)
    }
    Write-Host 'For ReShade or another mod: choose Ignore only if you know they can coexist.'
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$backup = Join-Path $game "backup-amd-presr-$stamp"
for ($n = 2; Test-Path -LiteralPath $backup; $n++) { $backup = Join-Path $game ("backup-amd-presr-$stamp-{0:D2}" -f $n) }
$skipBackup = $false
$toMove = @()
# Files the user chose to keep. The install step must not overwrite these.
$keep = @{}

foreach ($f in $found) {
    $isTarget = ($f.Name -ieq $Proxy)
    # A previous install of this product may use another basename, or an unrelated
    # OptiScaler may have been copied here. VersionInfo alone cannot prove ownership.
    $wasInstalled = ($f.Name -ieq $priorProxy -and $priorHash -and (Get-Sha256 $f.Path) -eq $priorHash)
    if ($f.IsOptiScaler -or $wasInstalled) {
        # A repeated install should neither move nor back up an identical proxy.
        if ($isTarget -and (Get-Sha256 $f.Path) -eq $proxyPin) {
            $proxyOwned = [bool]$wasInstalled
            $keep[$f.Name] = $true
            continue
        }
        if ($NonInteractive -and !$wasInstalled) {
            # Legacy installs have no checksum. Only update that exact recorded
            # proxy in place (with a backup), never relocate a second mod.
            if (!$isTarget -or !$legacyRecord -or $f.Name -ine $priorProxy) {
                Fail "Unverified OptiScaler file: $($f.Name). Existing copy preserved."
            }
        }
        if ($isTarget) {
            if ($NonInteractive) {
                $toMove += $f
                continue
            }
            $choice = Ask-Choice ("{0} is already an OptiScaler install. How to continue?" -f $f.Name) @(
                'Cancel install'
                'Backup existing files, then install'
                'Direct overwrite (clean in-place overwrite)'
            )
            switch ($choice) {
                1 { Write-Host 'Cancelled.'; Pause-Exit 0 }
                2 {
                    $skipBackup = $false
                    $toMove += $f
                }
                3 {
                    $skipBackup = $true
                    # Direct overwrite: do not move or backup; Install-One overwrites directly
                }
            }
        } else {
            # An existing OptiScaler proxy with a DIFFERENT name (e.g. winmm.dll while installing dxgi.dll).
            # Two OptiScaler proxies will hook the process twice, causing crashes / double injection.
            if ($NonInteractive) {
                Write-Host ("{0} is a previous OptiScaler proxy — moving to backup to prevent duplicate injection with {1}." -f $f.Name, $Proxy) -ForegroundColor Yellow
                $toMove += $f
                continue
            }
            $choice = Ask-Choice ("{0} is a previous OptiScaler proxy (cannot coexist with {1}; causes double injection). How to continue?" -f $f.Name, $Proxy) @(
                'Cancel install'
                'Move previous OptiScaler proxy to backup (Recommended)'
                'Ignore and leave in place (Not recommended; may crash)'
            )
            switch ($choice) {
                1 { Write-Host 'Cancelled.'; Pause-Exit 0 }
                2 { $toMove += $f }
                3 {
                    $keep[$f.Name] = $true
                    Write-Host ("WARNING: Leaving {0} in place alongside {1}." -f $f.Name, $Proxy) -ForegroundColor Red
                }
            }
        }
    } else {
        if ($NonInteractive) {
            if ($isTarget) {
                Fail ("{0} exists and is not OptiScaler. Refusing to overwrite in -NonInteractive. Backup/remove it or pick another -Proxy." -f $f.Name)
            }
            Write-Host ("WARNING: {0} exists (not OptiScaler); leaving it." -f $f.Name)
            $keep[$f.Name] = $true
            continue
        }
        $choice = Ask-Choice ("{0} exists and is not OptiScaler. How to continue?" -f $f.Name) @(
            'Cancel install'
            'Backup and move aside, then install'
            'Ignore and continue (keep this file)'
        )
        switch ($choice) {
            1 { Write-Host 'Cancelled.'; Pause-Exit 0 }
            2 { $toMove += $f }
            3 {
                if ($isTarget) {
                    Fail ("You chose to keep {0}, but that is also the proxy name we would install as. Pick a different -Proxy (e.g. winmm.dll) or choose Backup and move aside." -f $f.Name)
                }
                $keep[$f.Name] = $true
                Write-Host ("Keeping {0}." -f $f.Name)
            }
        }
    }
}

# Lazily create one backup per changed file. Retain the old proxy under its original
# name in this timestamped subfolder, outside the game's DLL search directory.
foreach ($f in $toMove) {
    $savedProxy = Join-Path $backup $f.Name
    Assert-InstallPath $f.Path
    Assert-InstallPath $savedProxy
    [void][IO.Directory]::CreateDirectory($backup)
    Move-Item -LiteralPath $f.Path -Destination $savedProxy -ErrorAction Stop
    $undo.Push(@{ Path=$f.Path; Previous=$savedProxy; Hash=$null })
    Write-Host ("Moved {0} -> backup" -f $f.Name)
}

# Do not truncate an active file if the copy or write fails (e.g. full disk).
function Write-Staged([string]$path, [scriptblock]$writer, [string]$hash = '') {
    Assert-InstallPath $path
    $tempFile = Join-Path (Split-Path -Parent $path) ([IO.Path]::GetRandomFileName())
    try {
        & $writer $tempFile
        $written = Get-Sha256 $tempFile
        if ($hash -and $written -ne $hash) { throw "File verification failed: $path" }
        $previous = $null
        if ([IO.File]::Exists($path)) {
            $previous = Join-Path (Split-Path -Parent $path) ([IO.Path]::GetRandomFileName())
            [IO.File]::Replace($tempFile, $path, $previous)
        } else { [IO.File]::Move($tempFile, $path) }
        $undo.Push(@{ Path=$path; Previous=$previous; Hash=$written })
    } finally { if ([IO.File]::Exists($tempFile)) { [IO.File]::Delete($tempFile) } }
}

function Install-One([string]$src, [string]$rel, [string]$expectedHash = '') {
    if ($keep.ContainsKey($rel)) {
        Write-Host ("Skip (user kept existing file): {0}" -f $rel)
        return
    }
    $dest = Join-Path $game $rel
    Assert-InstallPath $dest
    # Reuse a verified file that is already at the destination (e.g. weights/pass in game dir).
    try {
        $srcFull = [IO.Path]::GetFullPath($src)
        $destFull = [IO.Path]::GetFullPath($dest)
        if ($srcFull -ieq $destFull) {
            Write-Host ("Skip (already in place): {0}" -f $rel)
            return
        }
    } catch { }
    try {
        if (Test-Path -LiteralPath $dest) {
            if (-not (Test-Path -LiteralPath $dest -PathType Leaf)) { Fail "Not a file: $dest" }
            if ((Get-Sha256 $src) -eq (Get-Sha256 $dest)) { return }
            if (-not $skipBackup) {
                $save = Join-Path $backup $rel
                Assert-InstallPath $save
                $sdir = Split-Path -Parent $save
                if ($sdir) { [void][System.IO.Directory]::CreateDirectory($sdir) }
                Copy-Item -LiteralPath $dest -Destination $save -Force
            }
        }
        $ddir = Split-Path -Parent $dest
        if ($ddir) { [void][System.IO.Directory]::CreateDirectory($ddir) }
        if (-not $expectedHash) { $expectedHash = Get-Sha256 $src }
        Write-Staged $dest { param($target) [IO.File]::Copy($src, $target) } $expectedHash
    } catch [System.IO.IOException] {
        Fail @"
Install failed on $rel :
  $($_.Exception.Message)

The file is probably locked by a running game.
Close the game completely, then run KUR.bat again.
Partial files (if any) are under:
  $backup
"@
    }
}

function Set-IniSettings([string]$iniPath, [string]$sectionName, [System.Collections.IDictionary]$settings) {
    if (-not (Test-Path -LiteralPath $iniPath -PathType Leaf)) { return }
    $lines = [System.Collections.Generic.List[string]]::new()
    $lines.AddRange([System.IO.File]::ReadAllLines($iniPath))
    $changed = $false
    $sectionIdx = -1
    for ($i = 0; $i -lt $lines.Count; ++$i) {
        if ($lines[$i] -match ('^\s*\[' + [regex]::Escape($sectionName) + '\]\s*(?:[;#].*)?$')) {
            $sectionIdx = $i
            break
        }
    }
    if ($sectionIdx -lt 0) {
        $changed = $true
        $lines.Add("")
        $lines.Add("[$sectionName]")
        foreach ($k in $settings.Keys) {
            $lines.Add("$k = $($settings[$k])")
        }
    } else {
        $endIdx = $sectionIdx + 1
        while ($endIdx -lt $lines.Count -and $lines[$endIdx] -notmatch '^\s*\[') { ++$endIdx }
        foreach ($k in $settings.Keys) {
            $found = $false
            for ($i = $sectionIdx + 1; $i -lt $endIdx; ++$i) {
                if ($lines[$i] -match ('^\s*' + [regex]::Escape($k) + '\s*=')) {
                    if ($lines[$i] -notmatch ('^\s*' + [regex]::Escape($k) + '\s*=\s*' + [regex]::Escape([string]$settings[$k]) + '\s*(?:[;#].*)?$')) {
                        $lines[$i] = "$k = $($settings[$k])"
                        $changed = $true
                    }
                    $found = $true
                    break
                }
            }
            if (-not $found) {
                $changed = $true
                $lines.Insert($endIdx, "$k = $($settings[$k])")
                ++$endIdx
            }
        }
    }
    if (!$changed) { return }
    Write-Staged $iniPath { param($target) [IO.File]::WriteAllLines($target, $lines, [Text.UTF8Encoding]::new($true)) }
}

Write-Host ''
Write-Host "Installing OptiScaler as $Proxy ..." -ForegroundColor Cyan

$ini = Join-Path $release 'OptiScaler.ini'
$gameIni = Join-Path $game 'OptiScaler.ini'
if (Test-Path -LiteralPath $ini -PathType Leaf) {
    if (-not (Test-Path -LiteralPath $gameIni -PathType Leaf)) {
        # First install: copy package ini. Upgrades keep the game ini and upsert [DlssNr] keys below.
        Install-One $ini 'OptiScaler.ini'
    }
}
# Install the packaged Mochizuki adapter alongside the other backends.
$mzDll = Join-Path $release 'MochizukiNrRuntime.dll'
if (Test-Path -LiteralPath $mzDll -PathType Leaf) {
    $mzData = Join-Path $release 'dlssnr-amd'
    $mzManifest = Join-Path $game 'Mochizuki-install.sha256'
    $mzOwned = [ordered]@{}
    if (Test-Path -LiteralPath $mzManifest -PathType Leaf) {
        # Old installers could list an identical model even if it predated the install.
        $priorFiles = [IO.File]::ReadAllLines($mzManifest)
        $tracked = $priorFiles -contains '# Lemmylevni-owned-v1'
        foreach ($line in $priorFiles) {
            if ($line -notmatch '^([a-f0-9]{64}) \*(.+)$') { continue }
            $oldRel = $Matches[2]
            $oldHash = $Matches[1]
            if (-not $tracked -and $oldRel -match '(?i)^dlssnr-amd[\\/]dlssnr(-small)?\.bin$|^OptiScaler[\\/]') { continue }
            $mzOwned[$oldRel] = $oldHash
        }
    }
    function Install-MochizukiFile([string]$src, [string]$rel) {
        $dest = Join-Path $game $rel
        Assert-InstallPath $dest
        $expected = Get-Sha256 $src
        $sameFile = (Test-Path -LiteralPath $dest -PathType Leaf) -and (Get-Sha256 $dest) -eq $expected
        if ($sameFile) {
            if ($mzOwned.Contains($rel) -and $mzOwned[$rel] -ne $expected) { $mzOwned.Remove($rel) }
            return
        }
        Install-One $src $rel $expected
        $mzOwned[$rel] = $expected
    }
    Install-MochizukiFile $mzDll 'MochizukiNrRuntime.dll'
    $deps = Join-Path $release 'OptiScaler'
    if (Test-Path -LiteralPath $deps) {
        Get-ChildItem -LiteralPath $deps -Recurse -File | ForEach-Object {
            $rel = Join-Path 'OptiScaler' $_.FullName.Substring($deps.Length).TrimStart('\','/')
            if ($rel -notmatch '(?i)(?:^|[\\/])(?:daniel[^\\/]*|neuralhub[^\\/]*|lmxxf[^\\/]*|dlssnr_amd_[^\\/]*|rdna2nrruntime[^\\/]*)(?:[\\/]|$)') {
                Install-MochizukiFile $_.FullName $rel
            }
        }
    }
    Get-ChildItem -LiteralPath $mzData -Recurse -File | ForEach-Object {
        $rel = Join-Path 'dlssnr-amd' $_.FullName.Substring($mzData.Length).TrimStart('\','/')
        Install-MochizukiFile $_.FullName $rel
    }
    foreach ($copy in $nrCopies) { Install-MochizukiFile $copy.Source $copy.Target }
    # Lemmylevni: OpenFG and OpenSR (OpenNeuralRendering, built from source) beside OptiScaler, in the same manifest so
    # the uninstaller takes back exactly what this put there.
    foreach ($rt in @(@('OpenFgRuntime.dll', 'openfg'), @('OpenSrRuntime.dll', 'opensr'))) {
        $rtDll = Join-Path $release $rt[0]
        $rtDir = Join-Path $release $rt[1]
        if (!(Test-Path -LiteralPath $rtDll -PathType Leaf) -or !(Test-Path -LiteralPath $rtDir -PathType Container)) { continue }
        Install-MochizukiFile $rtDll $rt[0]
        Get-ChildItem -LiteralPath $rtDir -Recurse -File | ForEach-Object {
            Install-MochizukiFile $_.FullName (Join-Path $rt[1] $_.FullName.Substring($rtDir.Length).TrimStart('\','/'))
        }
    }
    $ownedFiles = @('# Lemmylevni-owned-v1') + @($mzOwned.GetEnumerator() | ForEach-Object { '{0} *{1}' -f $_.Value, $_.Key })
    Write-Staged $mzManifest { param($target) [IO.File]::WriteAllLines($target, [string[]]$ownedFiles, [Text.UTF8Encoding]::new($true)) }
}

$settings = [ordered]@{ NrBackend = $activeBackend }
if (-not $existingIni) { $settings['Enabled'] = 'true'; $settings['RunBeforeSR'] = 'true'; $settings['PresentWithoutUpscaler'] = 'true' }
Set-IniSettings $gameIni 'DlssNr' $settings

# Optional copies are part of this transaction. The controller has already
# checked the selected PE files. A failed second write rolls back the first,
# the INI, the manifest, and every replaced file before proxy activation.
if ($NvngxDlssg -or $NvngxDlss) {
    $nvList = Join-Path $game 'Lemmylevni-nvngx.sha256'
    $nvOwned = @{}
    if (Test-Path -LiteralPath $nvList -PathType Leaf) {
        foreach ($line in [IO.File]::ReadAllLines($nvList)) {
            if ($line -match '^([a-f0-9]{64}) \*(nvngx_dlssg\.dll|opensr[\\/]nvngx_dlss\.dll)$') {
                $nvOwned[$Matches[2].Replace('/','\')] = $Matches[1]
            }
        }
    }
    foreach ($entry in @(@($NvngxDlssg,'nvngx_dlssg.dll'), @($NvngxDlss,'opensr\nvngx_dlss.dll'))) {
        $source = $entry[0]
        $rel = $entry[1]
        if (!$source) { continue }
        if (!(Test-Path -LiteralPath (Join-Path $game 'OpenSrRuntime.dll') -PathType Leaf)) {
            Write-Host "NV: OpenFG/OpenSR kurulmamış. $rel kopyalanmadı."
            continue
        }
        $path = Join-Path $game $rel
        Assert-InstallPath $path
        if ([IO.File]::Exists($path) -and (!$nvOwned.ContainsKey($rel) -or (Get-Sha256 $path) -ne $nvOwned[$rel])) {
            Write-Host "NV: Oyunun mevcut dosyası korundu. $rel"
            continue
        }
        $digest = Get-Sha256 $source
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $path))
        Write-Staged $path { param($target) [IO.File]::Copy($source, $target) } $digest
        $nvOwned[$rel] = $digest
        Write-Host "NV: $rel kopyalandı."
    }
    if ($nvOwned.Count) {
        $rows = [string[]]@($nvOwned.Keys | Sort-Object | ForEach-Object { '{0} *{1}' -f $nvOwned[$_], $_ })
        Write-Staged $nvList { param($target) [IO.File]::WriteAllLines($target,$rows,[Text.UTF8Encoding]::new($false)) }
    }
}

# Uninstallation also runs through the package's KUR.bat. Leave the game's own
# uninstallers untouched and do not install a second set of scripts in the game.
# Small install record so Uninstall knows which proxy name this install used.
# An empty pin marks a file that already existed and was not ours.
$installMark = Join-Path $game 'amd-presr-install.txt'
Write-Staged $installMark {
    param($target)
    @(
        'project=OptiScaler AMD pre-SR',
        'architecture=x64',
        ('proxy=' + $Proxy),
        ('proxy_sha256=' + $(if ($proxyOwned) { $proxyPin } else { '' })),
        ('ini_sha256=' + $(if ($iniOwned) { Get-Sha256 $gameIni } else { '' })),
        ('backend=' + $activeBackend),
        ('ini=' + $(if ($iniOwned) { 'created' } else { 'kept' })),
        ('installed=' + (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')),
        ('game=' + $game)
    ) -join "`r`n" | Set-Content -LiteralPath $target -Encoding ASCII
}
Write-Host "Wrote install record: $installMark" -ForegroundColor Green

# Activate only after the runtime, settings and ownership records have been written.
Install-One (Join-Path $release 'OptiScaler.dll') $Proxy $proxyPin

Write-Host ''
while ($undo.Count) {
    $item = $undo.Pop()
    # A moved proxy is a permanent backup. Only discard the transient Replace backup.
    if ($item.Previous -and $item.Hash) {
        try { [IO.File]::Delete($item.Previous) }
        catch { Write-Host "Temporary backup kept: $($item.Previous)" -ForegroundColor Yellow }
    }
}
Write-Host 'Install SUCCEEDED.' -ForegroundColor Green
Pause-Exit 0
