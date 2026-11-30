"""Surgical changes to the sealed 1.1.2 installer; never replace its Daniel helpers."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

BASE_TRANSACTION_SHA256 = '9073709421d459212f27ea6ea9a12a5369c30ffb92134841b38f0745ff2e31d5'
DEFAULTS = {
    'DlssNr': {'F5ConfidenceEnterPercent': '15', 'F5ConfidenceExitPercent': '10'},
    'FrameGen': {'LemmylevniXeFgPacing': 'auto'},
}
HELPER = b'''# 1.1.3: only absent keys acquire defaults; an existing value belongs to the user.
function H113-ProfileDefaults($Path){
 $ini=Modern-Ini $Path
 foreach($item in @(
  @('DlssNr','F5ConfidenceEnterPercent','15'),
  @('DlssNr','F5ConfidenceExitPercent','10'),
  @('FrameGen','LemmylevniXeFgPacing','auto')
 )){
  if(-not $ini.Contains($item[0]) -or -not $ini[$item[0]].Contains($item[1])){
   H024-IniSet $Path $item[0] $item[1] $item[2]
  }
 }
}
'''


def replace_once(data, old, new, label):
    if data.count(old) != 1:
        raise RuntimeError('Pinned installer anchor differs: ' + label)
    return data.replace(old, new, 1)


def transaction(data: bytes) -> bytes:
    if sha256(data).hexdigest() != BASE_TRANSACTION_SHA256:
        raise RuntimeError('Expected the sealed 1.1.2 transaction bytes')
    data = replace_once(data, b'function H024-Profile(', HELPER + b'function H024-Profile(', 'helper')
    data = replace_once(data, b"  return\n }\n $keys=@('Enabled','ApplyAfterRR','PresentWithoutUpscaler')",
                        b"  H113-ProfileDefaults $Path\n  return\n }\n $keys=@('Enabled','ApplyAfterRR','PresentWithoutUpscaler')",
                        'Daniel profile early return')
    data = replace_once(data, b' H024-IniSet $Path Menu Language tr\n}',
                        b' H024-IniSet $Path Menu Language tr\n H113-ProfileDefaults $Path\n}',
                        'validated Mochi profile completion')
    return data


def apply(stage: Path, old_files: dict, new_identities: dict) -> dict:
    """The caller must first verify the complete immutable baseline seal."""
    changed = {}

    def edit(relative, transform):
        path = stage / relative
        before = path.read_bytes()
        expected = old_files[relative]['sha256']
        if sha256(before).hexdigest() != expected:
            raise RuntimeError('Installer input differs from baseline: ' + relative)
        after = transform(before)
        path.write_bytes(after)
        changed[relative] = {'before': expected, 'after': sha256(after).hexdigest()}

    edit('installer/h024/transaction.ps1', lambda data: replace_once(
        transaction(data), b"product_version='1.1.2';", b"product_version='1.1.3';", 'transaction version'))
    for name in ('components.ps1', 'v156-metadata.ps1'):
        edit('installer/h024/' + name, lambda data: replace_once(
            data, b"-NotePropertyName product_version -NotePropertyValue '1.1.2'",
            b"-NotePropertyName product_version -NotePropertyValue '1.1.3'", 'receipt version'))
    edit('installer/h024/diagnostics.ps1', lambda data: replace_once(
        data, b"version='1.1.2';executable=", b"version='1.1.3';executable=", 'diagnostics version'))

    def pins(data):
        for role in ('dxgi', 'd3d9', 'opengl32'):
            relative = 'opennr/x86/' + role + '.dll'
            old = ("'" + role + ".dll'='" + old_files[relative]['sha256'] + "'").encode('ascii')
            new = ("'" + role + ".dll'='" + new_identities[relative]['sha256'] + "'").encode('ascii')
            data = replace_once(data, old, new, role + ' parser pin')
        return data

    edit('installer/h024/layout.ps1', pins)

    def labels(data):
        values = json.loads(data.decode('utf-8-sig'))
        for key in ('ui.1552f63c9fa2d6f4', 'ui.2ad3679163b4a729', 'ui.b0aded0ce4f5deae', 'ui.b8b619770630b731'):
            if values[key].count('Lemmylevni 1.1.2') != 1:
                raise RuntimeError('Pinned installer label differs: ' + key)
            values[key] = values[key].replace('Lemmylevni 1.1.2', 'Lemmylevni 1.1.3', 1)
        return (json.dumps(values, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    edit('installer/tr-TR.json', labels)
    return {'schema': 1, 'changes': changed, 'absent_only_defaults': DEFAULTS,
            'base_transaction_sha256': BASE_TRANSACTION_SHA256,
            'profile_contract': {'auto': 'preserve; absent=0', 'legacy': 0, 'modern': 2}}
