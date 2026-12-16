"""AB. Remove embedded roots from trusted CI shaders using the Windows SDK DXC."""
from hashlib import sha256

from ab_source import init_folder
from packages import kits
from shaders import run
from z_select import _parts


def strip(blobs: tuple[bytes, ...], *, scratch='ab-strip') -> tuple[bytes, ...]:
    """Preserve input order. Expose only the complete rootless containers."""
    if type(blobs) is not tuple or len(blobs) != 25:
        raise ValueError('AB strip expects the 25 trusted sample shaders')
    folder = init_folder(scratch)
    dxc, _ = kits()
    programs = set()
    outputs = []
    for blob in blobs:
        # _parts validates bounds, distinct tags and all four required payloads.
        before = _parts(blob)
        if b'RTS0' not in before or before[b'DXIL'][1] in programs:
            raise ValueError('AB strip missing root or repeated program')
        programs.add(before[b'DXIL'][1])
        token = sha256(blob).hexdigest()[:32]
        src, dest = folder / (token + '.in'), folder / (token + '.out')
        try:
            src.write_bytes(blob)
            # DXC ActOnBlob / UpdatePart operates on existing containers. run adds /Fo.
            run(dxc, ['/dumpbin', '/Qstrip_rootsignature'], src, dest)
            output = dest.read_bytes()
        finally:
            src.unlink(missing_ok=True)
            dest.unlink(missing_ok=True)
        after = _parts(output)
        if b'RTS0' in after:
            raise ValueError(f'AB strip retained root: {token}')
        for tag in (b'DXIL', b'PSV0', b'ISG1', b'OSG1'):
            if before[tag][1] != after[tag][1]:
                raise ValueError(f'AB strip changed {tag!r}: {token}')
        outputs.append(output)
    print(f'AB strip PASS distinct={len(programs)} RTS0=0 DXIL/PSV0/ISG1/OSG1=unchanged')
    return tuple(outputs)
