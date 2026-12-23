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
        return one(blob, b'; Auto keeps a ready NR network on compatible native DX12 pre-SR transitions. Set false to disable.\nMochizukiContinuity=auto\n',
                   b'; Experimental pre-SR vertical cuts. Requires explicit opt-in.\nMochizukiContinuity=false\n')
    if path == 'OptiScaler/Config.h':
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
        comment = b'    // Anything else is auto.\n    CustomOptional<std::string> MochizukiDynamicResolution'
        return one(blob, comment, comment.replace(b'    CustomOptional<std::string>',
                   b'    CustomOptional<bool> MochizukiContinuity { false };\n    CustomOptional<std::string>'))
    if path == 'OptiScaler/Config.cpp':
        blob = one(blob, b'            LegacyFlowRepair.set_from_config(readBool("DlssNr", "LegacyFlowRepair"));\n', b'')
        return one(blob, b'        ini.SetValue("DlssNr", "LegacyFlowRepair",\n'
                         b'                     GetBoolValue(Instance()->LegacyFlowRepair.value_for_config()).c_str());\n', b'')
    if path == 'lemmylevni/Kur.ps1':
        return one(blob, b'Lemmylevni 2.1.17', b'Lemmylevni 2.1.16', 3)
    raise ValueError(path)


# The shallow CI checkout has no history. Pin both complete reviewed outputs here.
# smooth_lock.py also reconstructs the old blobs by reversing individual edit spans.
dx9 = {
    'tools/dx9-x86/proxy.cpp': (b"702414f0130cadd214ccca8f2ebb4ec1379d7779", b"c5e8b8eb89d277673a8c4465180bc96d535e6127"),
    'tools/dx9-x86/Transfer216.h': (b"70d5a10d32d747c0513dace75ad9f7be0dfb9e27", b"4a7e00318a95aedf8ac95c4a778983e203f90439"),
}


def original(entry):
    meta, name = entry.split(b'\t', 1)
    path = name.decode()
    if path in review['REVIEW']:
        prefix, current = meta.rsplit(b' ', 1)
        data = review['reverse'](path, git('cat-file', 'blob', current.decode()))
        meta = prefix + b' ' + review['oid'](data).encode()
    if path in dx9:
        prefix, oid = meta.rsplit(b' ', 1)
        accepted, previous = dx9[path]
        if oid != accepted:
            raise SystemExit('Unreviewed DX9 update ' + path)
        meta = prefix + b' ' + previous
    if path in ('OptiScaler.ini', 'OptiScaler/Config.h', 'OptiScaler/Config.cpp', 'lemmylevni/Kur.ps1'):
        prefix, oid = meta.rsplit(b' ', 1)
        data = restore(path, git('cat-file', 'blob', oid.decode()))
        meta = prefix + b' ' + subprocess.check_output(['git', 'hash-object', '--stdin'], input=data, cwd=root).strip()
    return meta + b'\t' + name + b'\0'


reviewed = b''.join(original(e) for e in entries.split(b'\0') if e)
if hashlib.sha256(reviewed).hexdigest() != pinned or git('diff', '--name-only', '--', *paths):
    raise SystemExit('Unreviewed timing, FG, DX9, configuration or installer change against 2.1.16')
print('PASS baseline217:', entries.count(bytes(1)), 'blobs against 2.1.16. Continuity defaults, release titles and two checked DX9 readback files, one option for the motion repair')
