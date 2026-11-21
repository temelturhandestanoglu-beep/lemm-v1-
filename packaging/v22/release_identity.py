"""Exact source identity shared by the 2.2 candidate gates."""
import hashlib
from pathlib import Path
import re


VERSION, RELEASE_BUILD = '2.2.0', 'candidate.1'
RESOURCE = Path('OptiScaler/resource.h')


def require_release_header(header, snapshot=None):
    data = header.read_bytes()
    if snapshot is not None and snapshot['files'].get(RESOURCE.as_posix()) != hashlib.sha256(data).hexdigest():
        raise RuntimeError('Release resource differs from the validated source snapshot')
    text = data.decode('utf-8-sig').replace('\r\n', '\n')
    for name, expected in (('VER_FORK_VERSION', VERSION), ('VER_FORK_RELEASE_BUILD', RELEASE_BUILD)):
        definitions = re.findall(rf'^\s*#\s*define\s+{name}\s+"([^"\r\n]+)"[ \t]*$', text, re.M)
        if definitions != [expected]:
            raise RuntimeError(f'Shared release {name} must be exactly {expected}')
    return VERSION
