"""Make a personal 2.1.17 installer with only the tested host DLL replaced."""
from hashlib import sha256
from pathlib import Path
import sys
import zipfile

BASE_SHA = 'e9aecd6c230df40e8aa04636d447c92cff1534e7b620bffb83d07a9749eaa28e'
DLL_SHA = '7592faf972eb45bdc47e3284a89b0352fc15ba211e3d78f393c598209fcbee50'
LIST_SHA = '13447e302a83cca1b73b35d8457fb244ec57df02d7d5764fec33c31db9a6ef51'
HOST = 'OptiScaler.dll'
SUMS = 'SHA256SUMS.txt'
KEY = b'MochizukiRenoFastUseExtrapolation'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def get_dll(ci):
    with zipfile.ZipFile(ci) as build:
        require(build.namelist().count(HOST) == 1, 'Ambiguous CI build')
        dll = build.read(HOST)
    offset = int.from_bytes(dll[60:64], 'little')
    require(dll[:2] == b'MZ' and dll[offset:offset+6] == b'PE\0\0\x64\x86', 'Invalid x64 host')
    options = b'Real passes\0Shared Fast 2 Pass\0Fast extrapolation\0'
    for marker in (KEY, options, b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin'):
        require(marker in dll, f'Missing menu or runtime reference {marker!r}')
    return dll


def make(base, ci, out):
    require(digest(base.read_bytes()) == BASE_SHA, 'Wrong original 2.1.17 ZIP')
    dll = get_dll(ci)
    with zipfile.ZipFile(base) as old:
        names = old.namelist()
        require(len(names) == len(set(n.casefold() for n in names)), 'Duplicate original entries')
        require(digest(old.read(HOST)) == DLL_SHA and KEY not in old.read(HOST), 'Wrong original host')
        manifest = old.read(SUMS)
        require(digest(manifest) == LIST_SHA, 'Original manifest mismatch')
        line = f'{DLL_SHA.upper()} *{HOST}\n'.encode()
        require(manifest.count(line) == 1, 'Unexpected manifest format')
        new_manifest = manifest.replace(line, f'{digest(dll).upper()} *{HOST}\n'.encode())
        with zipfile.ZipFile(out, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for name in names:
                data = dll if name == HOST else new_manifest if name == SUMS else old.read(name)
                dst.writestr(name, data)
        with zipfile.ZipFile(out) as final:
            require(final.namelist() == names, 'Contents changed')
            changed = [n for n in names if final.read(n) != old.read(n)]
            require(set(changed) == {HOST, SUMS} and final.read(HOST) == dll, 'Unexpected change')
            require(final.read(SUMS) == new_manifest, 'Unexpected manifest change')
            print('BASE_IDENTICAL_ENTRIES', len(names)-2, 'CHANGED', *changed)
            print('EXTRAPOLATION_CORE_SHA256', digest(dll))
            print('EXTRAPOLATION_MANIFEST_SHA256', digest(new_manifest))


if __name__ == '__main__':
    make(*(Path(x) for x in sys.argv[1:]))
