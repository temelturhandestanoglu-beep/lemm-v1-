"""Audit the standard full 2.1.18 installer and the Actions download, independently of the assembler.

  python sade217.py PUBLISHED_ZIP CI_ZIP RUNTIMES_FOLDER FULL_ZIP
  python sade217.py --download ACTIONS_ZIP FULL_ZIP
  python sade217.py --folder EXTRACTED_FOLDER
"""
from difflib import SequenceMatcher
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import zipfile

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
import renodx217  # noqa: E402

_spec = spec_from_file_location('lemmylevni_tam_paket', TOOLS / 'lemmylevni-tam-paket.py')
full = module_from_spec(_spec)
_spec.loader.exec_module(full)

BASE_SHA = '75558fefbe540597f057a036d81c46296d581f3fa17085d40e44993d67d2a617'
LIST_SHA = 'f8ddf66ca13f67a957e797d1c82a7500030e889ba0e85ef69a51865c6385ae48'
BASE = {
    'OptiScaler.dll': 'ebe5891e19b8010e2c281cc2c3a2aa52d9f3a927535a9779fcf905bb71a55aea',
    'MochizukiNrRuntime.dll': 'd6ff48ae57ccb6a4fdf4ea6cc24d070c819e455d04b579384d36749e58b511a3',
}
SUMS = 'SHA256SUMS.txt'
# New host and runtime features, absent from the published ZIP. The older display modes must not survive.
NEW = {
    'OptiScaler.dll': (b'Real passes\0Sade\0Fast extrapolation\0', b'Last NR path: Sade',
                       b'Takes back the average shift NR makes in light and colour',
                       "NR'nin ışıkta ve renkte bölge bölge".encode(), b'OpenFGPacerWithReShade', b'OSR_RRL_TEX',
                       b'Only {} KB of stack left'),
    'MochizukiNrRuntime.dll': (b'il_sade_ga', b'Fast 2 display rule: %s', b'Sade'),
}
GONE = (b'Corrects only a constant RGB shift that is safe across the whole frame.', b'MochizukiRenoFastSade',
        b'Shared Fast 2 Pass', b'Plain V1', b'Plain V2', b'Plain V3', b'Sade V1', b'Sade V2', b'Sade V3',
        b'il_sade1', b'il_sade2')
KEPT = {
    'OptiScaler.dll': (b'MochizukiRenoFastUseExtrapolation', b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin',
                       b'MochizukiNrCanKeep', b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue',
                       b'MochizukiNrDestroyAtExit', b'LemmyLevelMatch', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
    'MochizukiNrRuntime.dll': (b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin', b'MochizukiNrCanKeep',
                               b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue', b'MochizukiNrDestroyAtExit',
                               b'LEMMY_217_ADAPTIVE_VRAM'),
}
# The standard job rebuilds all three 32-bit proxies and their x64 host.
PROXIES = ('x86/d3d9.dll', 'x86/dxgi.dll', 'x86/opengl32.dll')
REBUILT = {'x86/OptiScalerDx9Host.exe', 'KUR.bat', 'kurulum/Kur.ps1', 'OKU.md'}
INI = 'OptiScaler.ini'
INI_GONE = ['; true or false - Default (auto) is false']   # OpenFGFinalImage's
INI_KEYS = {'OpenFGPacerWithReShade', 'HistoryTexture'}
# OpenFG and OpenSR, built from their sources at these commits (the open-runtimes job; upstream's 0.1.3 and 0.1.4).
RUNTIMES = {'OpenFgRuntime.dll': b'0.1.3', 'OpenSrRuntime.dll': b'0.1.4'}
SOURCES = 'OpenFG 127df876c3449bc1260220ac81df0737f2b129ee\nOpenSR e689b860dda5d9590f188ed22f83f99f8fe43d1e\n'
SOURCE_LIST = 'Licenses/OpenFG_OpenSR_KAYNAK.txt'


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


def is_runtime(name):
    return name in RUNTIMES or name.startswith(('openfg/', 'opensr/', 'Licenses/OpenFG', 'Licenses/OpenSR'))


def from_runtimes(folder, base):
    files = {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob('*') if p.is_file()}
    old = {n for n in base.namelist() if is_runtime(n)}
    require(files and all(is_runtime(n) for n in files), 'Not an OpenFG / OpenSR build')
    require(not any('nvngx' in n.lower() for n in files), 'An NVIDIA file in the OpenFG / OpenSR build')
    require(files.get(SOURCE_LIST, b'').decode().replace('\r\n', '\n') == SOURCES, 'OpenFG / OpenSR from other sources')
    for name, version in RUNTIMES.items():
        data = files.get(name, b'')
        pe = int.from_bytes(data[60:64], 'little')
        require(data[:2] == b'MZ' and data[pe:pe+6] == b'PE\0\0\x64\x86' and version in data, f'Invalid {name}')
    require({n for n in old if n.startswith('Licenses/')} <= set(files), 'A licence of OpenFG / OpenSR is missing')
    for part in ('openfg/', 'opensr/'):
        kernels = [n for n in files if n.startswith(part) and n.endswith('.spv')]
        before = [n for n in old if n.startswith(part) and n.endswith('.spv')]
        require(len(kernels) >= len(before) > 0, f'{part}: {len(kernels)} kernels, the published package has {len(before)}')
        require(all(files[n][:4] == b'\x03\x02\x23\x07' for n in kernels), f'{part}: not SPIR-V')
    print('RUNTIME_FILES', len(files), 'PUBLISHED', len(old), 'GONE', *sorted(old - set(files)))
    return files


def new_ini(old, new):
    # Two new keys with their notes, and one note of an old key. Nothing the published file sets may change.
    require(old.count(b'; Product 2.1.17-lemmylevni') == 1, 'old product version')
    old = old.replace(b'; Product 2.1.17-lemmylevni', b'; Product 2.1.18-lemmylevni')
    was, now = (t.decode('utf-8-sig').replace('\r\n', '\n').split('\n') for t in (old, new))
    values = [[line for line in t if line and not line.startswith(';')] for t in (was, now)]
    added = [line for line in values[1] if line.split('=')[0].strip() in INI_KEYS]
    require([line for line in values[1] if line not in added] == values[0], 'OptiScaler.ini: a published setting changed')
    require(sorted(added) == [f'{key}=auto' for key in sorted(INI_KEYS)], f'OptiScaler.ini: unexpected new keys {added}')
    gone = [line for tag, i, j, _, _ in SequenceMatcher(None, was, now, False).get_opcodes() if tag != 'equal' for line in was[i:j]]
    require(gone == INI_GONE, f'OptiScaler.ini: lines gone {gone}')


def from_ci(path, base):
    with zipfile.ZipFile(path) as ci:
        names = ci.namelist()
        require(len(names) == len({n.casefold() for n in names}), 'Ambiguous CI build')
        shaders = renodx217.ci_pair(ci)
        for name, published in renodx217.PUBLISHED.items():
            require(digest(shaders[name]) == published, f'CI changed a published shader: {name}')
        files = {name: ci.read(name) for name in BASE}
        for name, data in files.items():
            pe = int.from_bytes(data[60:64], 'little')
            require(data[:2] == b'MZ' and data[pe:pe+6] == b'PE\0\0\x64\x86', f'Invalid x64 build: {name}')
            for marker in NEW[name]:
                require(marker in data and marker not in base.read(name), f'{name}: missing 2.1.18 marker, {marker!r}')
            for marker in KEPT[name]:
                require(marker in data, f'{name}: missing {marker!r}')
        for marker in GONE:
            require(all(marker not in data for data in files.values()), f'Removed marker: {marker!r}')
        for name in REBUILT:
            files[name] = ci.read(name)
        for name in ('KUR.bat', 'kurulum/Kur.ps1', 'OKU.md'):
            source = TOOLS.parent / 'lemmylevni' / Path(name).name
            require(files[name].replace(b'\r\n', b'\n') == source.read_bytes().replace(b'\r\n', b'\n'), name)
        host = files['x86/OptiScalerDx9Host.exe']
        offset = int.from_bytes(host[60:64], 'little')
        require(host[:2] == b'MZ' and host[offset:offset+6] == b'PE\0\0\x64\x86', 'x64 bridge host')
        for name in PROXIES:
            files[name] = ci.read(name)
            pe = int.from_bytes(files[name][60:64], 'little')
            require(files[name][pe:pe+6] == b'PE\0\0\x4c\x01', f'Not a 32-bit build: {name}')
        files[INI] = ci.read(INI)
        new_ini(base.read(INI), files[INI])
        files |= {name: shaders[name] for name in renodx217.SADE}
        # The new runtime must run beside the published shaders: everything else CI made for it is the same bytes.
        # The published package holds identical shaders once, the installer writes the copies its index lists.
        old, copies, same, wrong = set(base.namelist()), full.aliases(base), 0, []
        for name in names:
            if name in files or name == SUMS or name in REBUILT:
                continue
            source = name if name in old else copies.get(name)
            if source is None:
                wrong.append(f'CI made a file the published package does not have: {name}')
            elif ci.read(name) != base.read(source):
                wrong.append(f'CI file differs from the published one: {name}')
            else:
                same += 1
        network = {n for n in old | set(copies) if n.startswith('dlssnr-amd/')} - set(full.MODELS)
        wrong += [f'CI did not make a published network file: {n}' for n in sorted(network - set(names))]
        for line in wrong[:40]:
            print(line)
        require(not wrong, f'{len(wrong)} CI file(s) do not match the published package, first: {wrong[:1]}')
        require(REBUILT <= old and same >= len(network - set(files)), f'Only {same} CI files compared')
        print('CI_IDENTICAL_FILES', same, 'OF_THEM_COPIES', sum(n in copies for n in names))
    return files


def verify(base_path, ci_path, runtimes, out):
    require(digest(base_path.read_bytes()) == BASE_SHA, 'Wrong published 2.1.17 + Extrapolation ZIP')
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(out) as final:
        names = set(base.namelist())
        require(digest(base.read(SUMS)) == LIST_SHA, 'Published manifest')
        for name, value in BASE.items():
            require(digest(base.read(name)) == value, f'Wrong published {name}')
        files = from_ci(ci_path, base)
        files.update(from_runtimes(runtimes, base))
        require(final.testzip() is None, 'Damaged package')
        check(final.namelist(), final.read)
        # Lines describe every changed and added file. No deletions or unreviewed deltas, even in openfg/opensr/.
        expected = {}
        for row in Path(__file__).with_name('delta218.tsv').read_text(encoding='utf8').splitlines():
            kind, value, name = row.split('\t')
            require(name not in expected and kind in ('+', '~'), row)
            expected[name] = (kind, value)
        actual = set(final.namelist())
        require(not names - actual, f'Deleted: {sorted(names - actual)}')
        changed = {n: ('~' if n in names else '+') for n in actual if n not in names or final.read(n) != base.read(n)}
        require(changed == {n: k for n, (k, _) in expected.items()},
                f'Unexpected or missing differences: {sorted(set(changed.items()) ^ {(n,k) for n,(k,_) in expected.items()})}')
        for name, data in files.items():
            require(final.read(name) == data, f'Does not match this CI build: {name}')
        for name, (kind, value) in sorted(expected.items()):
            body = final.read(name)
            require(name in files or name == SUMS, f'No source for {name}')
            require(value == 'build' or digest(body) == value, f'Unexpected content for {name}')
            print('DELTA', kind, name, digest(body))
        print('PUBLISHED_IDENTICAL_FILES', len(actual)-len(changed), 'CHANGED', len(names & changed.keys()),
              'ADDED', len(actual-names), 'GONE', 0)


def download(copy, full_path):
    with zipfile.ZipFile(copy) as a, zipfile.ZipFile(full_path) as b:
        paths = [n for n in a.namelist() if not n.endswith('/')]
        require('KUR.bat' in paths and set(paths) == set(b.namelist()), 'Wrong download layout')
        require(a.read(SUMS) == b.read(SUMS), 'Manifest differs from tested ZIP')
        check(paths, a.read)
        print('PASS download verified against tested installer', digest(a.read(SUMS)))


def check(names, read):
    require(len(names) == len({n.casefold() for n in names}), "Ambiguous entry")
    listed = rows(read(SUMS))
    require(set(names) - {SUMS} == set(listed), 'SHA256SUMS.txt and the package list different files')
    wrong = [n for n in listed if digest(read(n)) != listed[n]]
    require(not wrong, f'{len(wrong)} damaged file(s), first {wrong[:1]}')
    require(set(renodx217.SADE) <= set(listed) and all(listed[n] != v for n, v in BASE.items()), 'Not the Sade test package')
    print('VERIFIED_FILES', len(listed))


def check_folder(folder):
    names = [p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()]
    check(names, lambda n: (folder / n).read_bytes())
    print('SADE_MANIFEST_SHA256', digest((folder / SUMS).read_bytes()))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--folder':
        check_folder(Path(sys.argv[2]))
    elif len(sys.argv) == 5:
        verify(*(Path(x) for x in sys.argv[1:5]))
    elif len(sys.argv) == 4 and sys.argv[1] == '--download':
        download(*sys.argv[2:])
    else:
        sys.exit(__doc__)
