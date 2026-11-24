"""Exact release header gate; no candidate commit or binary hash is assumed."""
import hashlib
from pathlib import Path
import re


VERSION, RELEASE_BUILD = '2.3.6', 'final'
RESOURCE = Path('OptiScaler/resource.h')


def require_release_header(header, snapshot=None, *, version=VERSION, release_build=RELEASE_BUILD):
    data = Path(header).read_bytes()
    if snapshot is not None and snapshot['files'].get(RESOURCE.as_posix()) != hashlib.sha256(data).hexdigest():
        raise RuntimeError('Release resource differs from the validated source snapshot')
    text = data.decode('utf-8-sig').replace('\r\n', '\n')
    for name, expected in (('VER_FORK_VERSION', version), ('VER_FORK_RELEASE_BUILD', release_build)):
        values = re.findall(rf'^\s*#\s*define\s+{name}\s+"([^"\r\n]+)"[ \t]*$', text, re.M)
        if values != [expected]:
            raise RuntimeError(f'Shared release {name} must be exactly {expected}')
    return version
