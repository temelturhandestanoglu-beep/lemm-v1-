"""Surgical absent-only defaults on the sealed 1.1.4 installer."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

BASE_TRANSACTION_SHA256 = '8eac75d142312527cf7b6df574d8bf96c78869b15c3361a3b58d3778386ddbf0'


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
        raise RuntimeError('Expected the sealed 1.1.4 transaction bytes')
    defaults(e5_included)
    # Preserve the existing H113 absent-only implementation and both call sites.
    # Only append the newly accepted 1.1.5 keys to its existing default array.
    extra = (b"  @('Menu','LemmylevniStatusLine','false'),\n"
             b"  @('DlssNr','F5AutoFfxPercent','0'),\n"
             b"  @('DlssNr','GlFgInputWaitMs','0')")
    if e5_included:
        extra += b",\n  @('DxgiX86','SharedFence','false')"
    return replace_once(data,
        b"  @('Menu','LemmylevniStatusLine','false')", extra,
        'existing 1.1.4 absent-only defaults array')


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
        transaction(data, e5_included=e5_included), b"product_version='1.1.4';", b"product_version='1.1.5';", 'transaction version'))
    for name in ('components.ps1', 'v156-metadata.ps1'):
        edit('installer/h024/' + name, lambda data: replace_once(
            data, b"-NotePropertyName product_version -NotePropertyValue '1.1.4'",
            b"-NotePropertyName product_version -NotePropertyValue '1.1.5'", 'receipt version'))
    edit('installer/h024/diagnostics.ps1', lambda data: replace_once(
        data, b"version='1.1.4';executable=", b"version='1.1.5';executable=", 'diagnostics version'))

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
            if values[key].count('Lemmylevni 1.1.4') != 1:
                raise RuntimeError('Pinned installer label differs: ' + key)
            values[key] = values[key].replace('Lemmylevni 1.1.4', 'Lemmylevni 1.1.5', 1)
        return (json.dumps(values, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    edit('installer/tr-TR.json', labels)
    return {'schema': 1, 'changes': changed, 'absent_only_defaults': defaults(e5_included),
            'base_transaction_sha256': BASE_TRANSACTION_SHA256,
            'profile_contract': {'auto': 'preserve; absent=0', 'legacy': 0, 'modern': 2}}
