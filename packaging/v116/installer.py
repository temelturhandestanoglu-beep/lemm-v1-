"""Surgical absent-only defaults on the sealed 1.1.5 installer."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

BASE_TRANSACTION_SHA256 = '0e7094c79f8c827bba2d7f65993457e9b2c8213f1fa12ad66ba991a86c3f0baf'


def defaults(e5_included: bool) -> dict:
    if type(e5_included) is not bool:
        raise RuntimeError('The accepted E5 inclusion decision must be an explicit boolean')
    result = {'DlssNr': {'NrPresentWaitCapMs': '100', 'NrChromaFidelity': '0',
                         'F5AutoFfxPercent': '0', 'GlFgInputWaitMs': '0'},
              'Menu': {'LemmylevniStatusLine': 'false'}}
    if e5_included:
        result['DxgiX86'] = {'SharedFence': 'false'}
    return result



def replace_once(data, old, new, label):
    if data.count(old) != 1:
        raise RuntimeError('Pinned installer anchor differs: ' + label)
    return data.replace(old, new, 1)


def transaction(data: bytes, *, e5_included: bool) -> bytes:
    if sha256(data).hexdigest() != BASE_TRANSACTION_SHA256:
        raise RuntimeError('Expected the sealed 1.1.5 transaction bytes')
    defaults(e5_included)
    # Existing 1.1.5 defaults are already present. New defaults belong to their own accepted item.
    return data



def apply(stage: Path, old_files: dict, new_identities: dict, *, e5_included: bool) -> dict:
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
        transaction(data, e5_included=e5_included), b"product_version='1.1.5';", b"product_version='1.1.6';", 'transaction version'))
    for name in ('components.ps1', 'v156-metadata.ps1'):
        edit('installer/h024/' + name, lambda data: replace_once(
            data, b"-NotePropertyName product_version -NotePropertyValue '1.1.5'",
            b"-NotePropertyName product_version -NotePropertyValue '1.1.6'", 'receipt version'))
    edit('installer/h024/diagnostics.ps1', lambda data: replace_once(
        data, b"version='1.1.5';executable=", b"version='1.1.6';executable=", 'diagnostics version'))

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
            if values[key].count('Lemmylevni 1.1.5') != 1:
                raise RuntimeError('Pinned installer label differs: ' + key)
            values[key] = values[key].replace('Lemmylevni 1.1.5', 'Lemmylevni 1.1.6', 1)
        return (json.dumps(values, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    edit('installer/tr-TR.json', labels)
    return {'schema': 1, 'changes': changed, 'absent_only_defaults': defaults(e5_included),
            'base_transaction_sha256': BASE_TRANSACTION_SHA256,
            'profile_contract': {'auto': 'preserve; absent=0', 'legacy': 0, 'modern': 2}}
