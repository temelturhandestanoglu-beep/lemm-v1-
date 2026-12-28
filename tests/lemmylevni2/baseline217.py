"""Compare the full timing/config and legacy bridge trees with the accepted source."""
import hashlib
from pathlib import Path
import subprocess
import runpy

review = runpy.run_path(str(Path(__file__).resolve().with_name("timing_review217.py")))
root = Path(__file__).resolve().parents[2]
paths = ['OptiScaler/framegen', 'OptiScaler/low_latency', 'OptiScaler/proxies/XeFGPacing.h',
         'OptiScaler.ini', 'OptiScaler/Config.h', 'OptiScaler/Config.cpp',
         'tools/dx9-x86', 'lemmylevni/Kur.ps1']
# Derived once from git ls-tree -rz 1a44bfe290282808d79ccdfa20b86d04b3a36e81.
pinned = 'df2cb36241c2b86f382be4bc2fb89bd29c610a14ec2e14d59814bf7c668e7f59'
def git(*args):
    return subprocess.check_output(['git', *args], cwd=root)
tree = git('write-tree', '--missing-ok').strip().decode()
entries = git('ls-tree', '-rz', tree, '--', *paths)
# Undo just the three reviewed release edits in memory. Compare all original tree records,
# including their paths and modes, to the pinned 2.1.16 tree. No exclusions for whole files.
def restore(path, blob):
    def one(text, old, new, count=1):
        assert text.count(old) == count, path
        return text.replace(old, new)

    if path == 'OptiScaler.ini':
        # 23 Dec 2026, the owner: OpenFG and OpenSR as in OpenNR 0.8.1. Two keys with their notes, and the note of a third.
        blob = one(blob, b"; With ReShade loaded by OptiScaler (LoadReShade): OptiScaler presents and paces 2X and 3X too, as it does 4X and up\n"
                         b"; (Streamline's 2X/3X generated frames did not reach the screen in Cyberpunk). false = Streamline paces 2X/3X.\n"
                         b"; true or false - Default (auto) is true\nOpenFGPacerWithReShade=auto\n", b'')
        blob = one(blob, b"; Diagnostics. L and M: the previous frames kept in textures and read through the hardware filter, 4 to 10% faster\n"
                         b"; than in buffers, the same quality against NVIDIA's image (not the same bits). Used on RX 9000 in D3D12 games with\n"
                         b"; HistoryFilter=false; elsewhere (RX 7000, HistoryFilter=true) the history stays in buffers and the OpenSR log says why.\n"
                         b"; false keeps it in buffers everywhere. Not in the Ins menu.\n; true or false - Default (auto) is true\nHistoryTexture=auto\n\n", b'')
        blob = one(blob, b'; true or false - Default (auto) is true for 32-bit games (OptiScaler64), false in the others\nOpenFGFinalImage=auto\n',
                   b'; true or false - Default (auto) is false\nOpenFGFinalImage=auto\n')
        return one(blob, b'; Auto keeps a ready NR network on compatible native DX12 pre-SR transitions. Set false to disable.\nMochizukiContinuity=auto\n',
                   b'; Experimental pre-SR vertical cuts. Requires explicit opt-in.\nMochizukiContinuity=false\n')
    if path == 'OptiScaler/Config.h':
        # OpenNR 0.8.1's two options, both off the picker, and the note on when the final image's OpenFG is on by itself.
        blob = one(blob, b'    // L and M on RX 9000: the previous frames in textures, read through the hardware filter (faster, the same quality)\n'
                         b'    CustomOptional<bool> OpenSrHistoryTexture { true };\n', b'')
        blob = one(blob, b'    // With ReShade loaded by OptiScaler: it presents and paces 2X and 3X itself too, as it does 4X and up\n'
                         b'    CustomOptional<bool> OpenFGPacerWithReShade { true };\n', b'')
        blob = one(blob, b" depth XeFG gets there. Unset, DllMain turns it on for the 32-bit games' host\n", b' depth XeFG gets there\n')
        blob = one(blob, b'    // Auto lets the pre-SR bridge check each transition. Explicit false in older profiles stays off.\n    CustomOptional<bool> MochizukiContinuity { true };\n', b'')
        # Owner's order of 23 Dec 2026, items 3 and 4: one option, off, for frame generation's copy of the guide motion.
        blob = one(blob, b"    // 2.1.17 test: frame generation reads a repaired copy of either engine's motion (amd/GuideRepair.h). NR never does.\n"
                         b'    CustomOptional<bool> LegacyFlowRepair { false };\n', b'')
        # 23 Dec 2026: the tone and colour match works area by area. Its description only, no value or option changed.
        blob = one(blob, b'default. Tone and colour match 0..1 (ToneMatch.h) takes back NR\'s average shift in light and colour, area by\n'
                         b'    // area. It is opt-in even when an earlier profile has corrections enabled. HUD guard 0..1 restores the game\'s\n'
                         b'    // HUD pixels.\n',
                   b'default. Tone and colour match 0..1 (2.1.16) corrects only a common RGB offset across the frame. It is\n'
                   b'    // opt-in even when an earlier profile has corrections enabled. HUD guard 0..1 restores the game\'s HUD pixels.\n')
        # 2.1.19: the old games' latency option, off (tools/dx9-x86/Latency219.h).
        blob = one(blob, b'    // 2.1.19, 32-bit games: the game begins each frame later by time it would only wait for NR (tools/dx9-x86/Latency219.h).\n'
                         b'    CustomOptional<bool> Game32LateStart { false };\n', b'')
        comment = b'    // Anything else is auto.\n    CustomOptional<std::string> MochizukiDynamicResolution'
        return one(blob, comment, comment.replace(b'    CustomOptional<std::string>',
                   b'    CustomOptional<bool> MochizukiContinuity { false };\n    CustomOptional<std::string>'))
    if path == 'OptiScaler/Config.cpp':
        for section, key, name in ((b'FrameGen', b'OpenFGPacerWithReShade', b'OpenFGPacerWithReShade'),
                                   (b'OpenSR', b'HistoryTexture', b'OpenSrHistoryTexture')):
            blob = one(blob, b'            %b.set_from_config(readBool("%b", "%b"));\n' % (name, section, key), b'')
            blob = one(blob, b'        ini.SetValue("%b", "%b",\n                     GetBoolValue(Instance()->%b.value_for_config()).c_str());\n'
                             % (section, key, name), b'')
        # 24 Dec 2026, general test: four settings were read under another name, or into another field, than they are saved from
        # (process217.py). As in OptiScaler's own later source.
        for new, old in ((b'readBool("Anisotropy", "ModifyComparison")', b'readBool("Anisotropy", "AFModifyComparison")'),
                         (b'readBool("Anisotropy", "ModifyMinMax")', b'readBool("Anisotropy", "AFModifyMinMax")'),
                         (b'XeFGLibrary.set_from_config(readWString("Libraries", "XeFGPath"))',
                          b'XeSSLibrary.set_from_config(readWString("Libraries", "XeFGPath"))'),
                         (b'XeLLLibrary.set_from_config(readWString("Libraries", "XeLLPath"))',
                          b'XeSSLibrary.set_from_config(readWString("Libraries", "XeLLPath"))')):
            blob = one(blob, new, old)
        blob = one(blob, b'            Game32LateStart.set_from_config(readBool("DlssNr", "Game32LateStart"));\n', b'')
        blob = one(blob, b'        ini.SetValue("DlssNr", "Game32LateStart",\n'
                         b'                     GetBoolValue(Instance()->Game32LateStart.value_for_config()).c_str());\n', b'')
        blob = one(blob, b'            LegacyFlowRepair.set_from_config(readBool("DlssNr", "LegacyFlowRepair"));\n', b'')
        return one(blob, b'        ini.SetValue("DlssNr", "LegacyFlowRepair",\n'
                         b'                     GetBoolValue(Instance()->LegacyFlowRepair.value_for_config()).c_str());\n', b'')
    if path == 'lemmylevni/Kur.ps1':
        # 2.1.20 moves the x64 writes into the rollback worker. Reverse only reviewed installer spans.
        assert review["oid"](blob) == "7e9a98b9d3e7bd1fd91e685e07d4fdbfd3c61c72"
        lines = blob.splitlines(keepends=True)
        for start, end, prior in (
            (533, 534, (
                b'$ozetler.Remove("$h\\OptiScaler.ini")\n'
            )),
            (531, 532, (
                b'# INI de\xc4\x9fi\xc5\x9febilen bir ayar dosyas\xc4\xb1d\xc4\xb1r. Sahipli\xc4\x9fi ini=yeni ile izlenir.\n'
            )),
            (527, 528, (
                b'else { $geriAl.Push(@{ Hedef=$ini; Ozet=(Sha256 $ini); Ini=$oncekiIni }) }\n'
            )),
            (520, 521, (
                b''
            )),
            (451, 452, (
                b''
            )),
            (419, 420, (
                b"    IniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $secim })\n"
                b"    # Kullan\xc4\xb1c\xc4\xb1n\xc4\xb1n NVIDIA dosyalar\xc4\xb1. Oyunun kendi nvngx_dlssg.dll'ine dokunulmaz; KALDIR yaln\xc4\xb1z bu listedekini,\n"
                b'    # \xc3\xb6zeti tutuyorsa siler.\n'
                b'    if ($nvDlssg -or $nvDlss) {\n'
                b"        $nvListe = Join-Path $oyun 'Lemmylevni-nvngx.sha256'\n"
                b'        $nvBizim = @{}\n'
                b'        if (Test-Path -LiteralPath $nvListe -PathType Leaf) {\n'
                b"            foreach ($s in [IO.File]::ReadAllLines($nvListe)) { if ($s -match '^([a-f0-9]{64}) \\*(.+)$') { $nvBizim[$Matches[2]] = $Matches[1] } }\n"
                b'        }\n'
                b"        foreach ($nv in @(@($nvDlssg, 'nvngx_dlssg.dll'), @($nvDlss, 'opensr\\nvngx_dlss.dll'))) {\n"
                b'            if (-not $nv[0]) { continue }\n'
                b'            if (-not (Test-Path -LiteralPath (Join-Path $oyun \'OpenSrRuntime.dll\') -PathType Leaf)) { Yaz "UYARI: OpenFG/OpenSR kurulmam\xc4\xb1\xc5\x9f; $($nv[1]) kopyalanmad\xc4\xb1." \'Yellow\'; break }\n'
                b'            $hedef = Join-Path $oyun $nv[1]\n'
                b'            if (-not (NvDosyaBizim $hedef $nv[1] $nvBizim)) {\n'
                b'                Yaz "Oyunda zaten $($nv[1]) var; ona dokunulmad\xc4\xb1, runtime onu kullan\xc4\xb1r." \'Yellow\'\n'
                b'                continue\n'
                b'            }\n'
                b'            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))\n'
                b'            $nvOzet = Sha256 $nv[0]\n'
                b'            try { DosyaYaz $hedef { param($yol) [IO.File]::Copy($nv[0], $yol) } $nvOzet }\n'
                b'            catch [IO.IOException] { Hata "$($nv[1]) yaz\xc4\xb1lamad\xc4\xb1: $($_.Exception.Message). Oyunu tamamen kapat\xc4\xb1p tekrar deneyin." }\n'
                b'            $nvBizim[$nv[1]] = $nvOzet\n'
                b'            Yaz "$($nv[1]) kopyaland\xc4\xb1." \'Green\'\n'
                b'        }\n'
                b'        if ($nvBizim.Count) {\n'
                b"            $nvSatirlar = [string[]]@($nvBizim.Keys | Sort-Object | ForEach-Object { '{0} *{1}' -f $nvBizim[$_], $_ })\n"
                b'            DosyaYaz $nvListe { param($yol) [IO.File]::WriteAllLines($yol, $nvSatirlar, [Text.UTF8Encoding]::new($false)) }\n'
                b'        }\n'
                b'    }\n'
            )),
            (410, 415, (
                b'    $log = & $psExe -NoProfile -ExecutionPolicy Bypass -File $setup -Root $paket -GameDir $oyun -Proxy $Proxy -NonInteractive -NoPause\n'
            )),
            (314, 315, (
                b''
            )),
            (310, 311, (
                b'            if ($onceki.ContainsKey($goreli)) { $ozetler[$goreli] = $ozet }\n'
            )),
            (309, 309, (
                b'        # Ayn\xc4\xb1 dosya \xc3\xb6nceden kullan\xc4\xb1c\xc4\xb1ya aitse onu \xc3\xbcstlenme.\n'
            )),
            (305, 306, (
                b''
            )),
            (291, 294, (
                b''
            )),
            (235, 237, (
                b"    $x86 = Test-Path -LiteralPath (Join-Path $oyun 'OptiScaler64\\Lemmylevni-kurulum.txt') -PathType Leaf\n"
                b"    $x64 = (Test-Path -LiteralPath (Join-Path $oyun 'amd-presr-install.txt') -PathType Leaf) -or\n"
                b"           (Test-Path -LiteralPath (Join-Path $oyun 'Mochizuki-install.sha256') -PathType Leaf)\n"
                b"    if ($x86 -and $x64) { Hata 'Bu klas\xc3\xb6rde iki kurulum kayd\xc4\xb1 var. Hi\xc3\xa7bir dosya kald\xc4\xb1r\xc4\xb1lmad\xc4\xb1.' }\n"
            )),
            (225, 229, (
                b''
            )),
            (221, 224, (
                b''
            )),
            (92, 113, (
                b'function Yazilabilir([string]$hedef) {\n'
            )),
            (44, 46, (
                b''
            )),
        ):
            lines[start:end] = [prior]
        blob = b''.join(lines)
        assert review["oid"](blob) == "1f525da54fc4d8a25239a019b159f9cdcb3c5349"
        return one(blob, b'Lemmylevni 2.1.20', b'Lemmylevni 2.1.16', 3)
    raise ValueError(path)


# The shallow CI checkout has no history. Pin both complete reviewed outputs here.
# smooth_lock.py also reconstructs the old blobs by reversing individual edit spans.
dx9 = {
    'tools/dx9-x86/proxy.cpp': (b"702414f0130cadd214ccca8f2ebb4ec1379d7779", b"c5e8b8eb89d277673a8c4465180bc96d535e6127"),
    'tools/dx9-x86/Transfer216.h': (b"70d5a10d32d747c0513dace75ad9f7be0dfb9e27", b"4a7e00318a95aedf8ac95c4a778983e203f90439"),
}


# 2.1.20: clear a preliminary delay at the speed floor (latency220.cpp). Everything it changes elsewhere is reversed line by line.
added = {'tools/dx9-x86/Latency219.h': b"01812c1a6f7b5eed9ec471ae44915bec1e7408d6"}


def original(entry):
    meta, name = entry.split(b'\t', 1)
    path = name.decode()
    if path in added:
        if meta.rsplit(b' ', 1)[1] != added[path]:
            raise SystemExit('Unreviewed ' + path)
        return b''
    reviewed_data = None
    if path in review['REVIEW']:
        prefix, current = meta.rsplit(b' ', 1)
        data = review['reverse'](path, git('cat-file', 'blob', current.decode()))
        reviewed_data = data
        meta = prefix + b' ' + review['oid'](data).encode()
    if path in dx9:
        prefix, oid = meta.rsplit(b' ', 1)
        accepted, previous = dx9[path]
        if oid != accepted:
            raise SystemExit('Unreviewed DX9 update ' + path)
        meta = prefix + b' ' + previous
    if path in ('OptiScaler.ini', 'OptiScaler/Config.h', 'OptiScaler/Config.cpp', 'lemmylevni/Kur.ps1'):
        prefix, oid = meta.rsplit(b' ', 1)
        data = restore(path, reviewed_data if reviewed_data is not None else git('cat-file', 'blob', oid.decode()))
        meta = prefix + b' ' + subprocess.check_output(['git', 'hash-object', '--stdin'], input=data, cwd=root).strip()
    return meta + b'\t' + name + b'\0'


original_entries = review['undo_additions222'](entries)
reviewed = b''.join(original(e) for e in original_entries.split(b'\0') if e)
if hashlib.sha256(reviewed).hexdigest() != pinned or git('diff', '--name-only', '--', *paths):
    raise SystemExit('Unreviewed timing, FG, DX9, configuration or installer change against 2.1.16')
print('PASS baseline217:', entries.count(bytes(1)), 'blobs against 2.1.16. Continuity defaults, release titles and two checked DX9 readback files, one option for the motion repair, OpenNR 0.8.1 OpenFG and OpenSR keys')
