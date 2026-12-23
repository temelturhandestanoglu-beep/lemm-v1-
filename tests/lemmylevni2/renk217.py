"""Make the 2.1.17 tone and colour test package: the published 2.1.17 + Extrapolation installer with OptiScaler.dll
replaced by this commit's build. Every other file stays byte for byte the published one. Not a release.

  python renk217.py PUBLISHED_ZIP CI_ZIP OUT_ZIP    make it and check every entry
  python renk217.py --folder FOLDER                 check an extracted or downloaded copy against its SHA256SUMS.txt
"""
from hashlib import sha256
from pathlib import Path
import sys
import zipfile

BASE_SHA = '75558fefbe540597f057a036d81c46296d581f3fa17085d40e44993d67d2a617'
LIST_SHA = 'f8ddf66ca13f67a957e797d1c82a7500030e889ba0e85ef69a51865c6385ae48'
CORE = 'OptiScaler.dll'
CORE_SHA = 'ebe5891e19b8010e2c281cc2c3a2aa52d9f3a927535a9779fcf905bb71a55aea'
RUNTIME = 'MochizukiNrRuntime.dll'
SUMS = 'SHA256SUMS.txt'
# What only the test's build holds, and what both builds must hold.
NEW = (b'Takes back the average shift NR makes in light and colour', 'NR\'nin ışıkta ve renkte bölge bölge'.encode())
GONE = (b'Corrects only a constant RGB shift that is safe across the whole frame.',)
KEPT = (b'MochizukiRenoFastUseExtrapolation', b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin', b'MochizukiNrCanKeep',
        b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue', b'MochizukiNrDestroyAtExit', b'LemmyLevelMatch',
        'LEMMY_GUARD_WARMUP'.encode('utf-16le'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def rows(manifest):
    out = {}
    for line in manifest.decode('utf-8').splitlines():
        value, _, name = line.partition(' *')
        require(len(value) == 64 and name and name not in out, f'Invalid manifest line {line!r}')
        out[name] = value.lower()
    return out


def new_core(path, base):
    with zipfile.ZipFile(path) as ci:
        require(ci.namelist().count(CORE) == 1, 'Ambiguous CI build')
        data, old = ci.read(CORE), base.read(CORE)
    pe = int.from_bytes(data[60:64], 'little')
    require(data[:2] == b'MZ' and data[pe:pe+6] == b'PE\0\0\x64\x86', 'Invalid x64 build')
    for marker in NEW:
        require(marker in data and marker not in old, f'Not a tone and colour test build: {marker!r}')
    for marker in GONE:
        require(marker not in data and marker in old, f'The old match is still there: {marker!r}')
    for marker in KEPT:
        require(marker in data and marker in old, f'Missing {marker!r}')
    return data


def make(base_path, ci_path, out):
    require(digest(base_path.read_bytes()) == BASE_SHA, 'Wrong published 2.1.17 + Extrapolation ZIP')
    with zipfile.ZipFile(base_path) as base:
        names, manifest = base.namelist(), base.read(SUMS)
        require(digest(manifest) == LIST_SHA and len(names) == len({n.casefold() for n in names}), 'Wrong published contents')
        require(digest(base.read(CORE)) == CORE_SHA, f'Wrong published {CORE}')
        core = new_core(ci_path, base)
        old, new = f'{CORE_SHA.upper()} *{CORE}\n'.encode(), f'{digest(core).upper()} *{CORE}\n'.encode()
        require(manifest.count(old) == 1, 'Manifest format changed')
        files = {CORE: core, SUMS: manifest.replace(old, new)}
        with zipfile.ZipFile(out, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for name in names:
                dst.writestr(name, files.get(name) or base.read(name))
        with zipfile.ZipFile(out) as final:
            require(final.namelist() == names and final.testzip() is None, 'Damaged package')
            changed = {n for n in names if final.read(n) != base.read(n)}
            require(changed == set(files), f'Unexpected change {sorted(changed)}')
            check(final.namelist(), final.read)
        print('PUBLISHED_IDENTICAL_FILES', len(names) - len(changed), 'CHANGED', *sorted(changed))
        print('RENK_FILE', CORE, digest(core))
        print('RENK_MANIFEST_SHA256', digest(files[SUMS]))


def check(names, read):
    listed = rows(read(SUMS))
    require(set(names) - {SUMS} == set(listed), 'SHA256SUMS.txt and the package list different files')
    wrong = [n for n in listed if digest(read(n)) != listed[n]]
    require(not wrong, f'{len(wrong)} damaged file(s), first {wrong[:1]}')
    require(listed[CORE] != CORE_SHA and RUNTIME in listed, 'Not the tone and colour test package')
    print('VERIFIED_FILES', len(listed))


def check_folder(folder):
    names = [p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()]
    check(names, lambda n: (folder / n).read_bytes())
    print('RENK_MANIFEST_SHA256', digest((folder / SUMS).read_bytes()))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--folder':
        check_folder(Path(sys.argv[2]))
    elif len(sys.argv) == 4:
        make(*(Path(x) for x in sys.argv[1:]))
    else:
        sys.exit(__doc__)
