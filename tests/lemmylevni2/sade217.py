"""Audit the standard full 2.1.23 installer and the Actions download, independently of the assembler.

  python sade217.py PUBLISHED_ZIP CI_ZIP RUNTIMES_FOLDER FULL_ZIP
  python sade217.py --download ACTIONS_ZIP FULL_ZIP
  python sade217.py --folder EXTRACTED_FOLDER
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import zipfile

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
import rdna4_219
import renodx217  # noqa: E402

_spec = spec_from_file_location('lemmylevni_tam_paket', TOOLS / 'lemmylevni-tam-paket.py')
full = module_from_spec(_spec)
_spec.loader.exec_module(full)

BASE_SHA = '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'
LIST_SHA = '7390d09913cd8f9d455598836334d5db403417d4ad6e66fe89844dfd6339ba0f'
BASE = {
    'OptiScaler.dll': 'a1dead345833cf88cc65ba1d5e780b1956ed46865e78f105be1dcfc1de8a6bd4',
    'MochizukiNrRuntime.dll': '88746674528b672b7cf14ee37dc7ccbdc042f186c2a58bcbfe34e58d6c8b2b5b',
}
SUMS = 'SHA256SUMS.txt'
# The new optional export is queried by the loader and provided by the paired runtime.
NEW = {name: (b'MochizukiNrHoldGridFrame',) for name in BASE}
NEW["OptiScaler.dll"] += (b'LemmyLookProfile', b'LemmyDualHalo', b'LemmyCompare221')
GONE = (b'Corrects only a constant RGB shift that is safe across the whole frame.', b'MochizukiRenoFastSade',
        b'Shared Fast 2 Pass', b'Plain V1', b'Plain V2', b'Plain V3', b'Sade V1', b'Sade V2', b'Sade V3',
        b'il_sade1', b'il_sade2',
        b'MochizukiRenoFastLessGhost', b'il_sade_ghost')   # tried for 2.1.19, failed its exam: arastirma/2.1.19/hayalet
KEPT = {
    'OptiScaler.dll': (b'MochizukiNrHoldGridTyped', b'MochizukiRenoFastVariant',
                       b'Real passes\0Sade\0Fast extrapolation\0Feedback\0Hybrid\0Edit strength\0Interleaved\0', b'Game32LateStart', b'Lower latency in old games', 'Eski oyunlarda gecikmeyi azalt'.encode(),
                       b'MochizukiRenoFastUseExtrapolation', b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin',
                       b'MochizukiNrCanKeep', b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue',
                       b'MochizukiNrDestroyAtExit', b'LemmyLevelMatch', 'LEMMY_GUARD_WARMUP'.encode('utf-16le'),
                       b'Real passes\0Sade\0Fast extrapolation\0', b'Last NR path: Sade', b'OpenFGPacerWithReShade', b'OSR_RRL_TEX'),
    'MochizukiNrRuntime.dll': (b'MochizukiNrHoldGridTyped', b'Mochizuki v0.1.2-alpha-hotfix abefa733', b'legacy_dark_decode', b'legacy_dark_reduce',
                               b'il_sade_ga', b'Fast 2 display rule: %s', b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin', b'MochizukiNrCanKeep',
                               b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue', b'MochizukiNrDestroyAtExit',
                               b'LEMMY_217_ADAPTIVE_VRAM'),
}
# The standard job rebuilds all three 32-bit proxies and their x64 host.
PROXIES = ('x86/d3d9.dll', 'x86/dxgi.dll', 'x86/opengl32.dll')
BRIDGE = {'x86/OptiScalerDx9Host.exe', *PROXIES}
INSTALLER = {'KUR.bat', 'OKU.md', 'kurulum/Kur.ps1', 'kurulum/Kaldir.ps1', 'kurulum/ONAR.ps1',
             'kurulum/install-amd-presr.ps1', 'kurulum/uninstall-amd-presr.ps1'}
INI = 'OptiScaler.ini'
# OpenFG and OpenSR, built from their sources at these commits (the open-runtimes job; upstream's 0.1.5 and 0.1.6).
RUNTIMES = {'OpenFgRuntime.dll': b'0.1.5', 'OpenSrRuntime.dll': b'0.1.6'}
SOURCES = 'OpenFG 07fbee70d6a9ef66fa28d6396e1ac9fe7e1f769b\nOpenSR 2258f200663f26ff769cd42d044af2fd8c3b83c8\n'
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


def kernel_changes():
    records = Path(__file__).with_name('kernels222.tsv').read_text(encoding='ascii').splitlines()
    changes = dict(line.split('\t') for line in records)
    require(len(records) == len(changes) == 25 and full.NEW_TILES <= changes.keys(), 'Runtime change list')
    return changes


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
    require(set(files) == old | full.NEW_TILES, f'OpenFG / OpenSR layout changed: {sorted(set(files) ^ old)}')
    approved = kernel_changes()
    for name in sorted(files.keys() - set(RUNTIMES) - {SOURCE_LIST}):
        if name in approved:
            require(digest(files[name]) == approved[name], f'Unreviewed runtime shader: {name}')
        else:
            require(name in old and files[name] == base.read(name), f'OpenFG / OpenSR asset changed: {name}')
    for part in ('openfg/', 'opensr/'):
        kernels = [n for n in files if n.startswith(part) and n.endswith('.spv')]
        before = [n for n in old if n.startswith(part) and n.endswith('.spv')]
        require(len(kernels) >= len(before) > 0, f'{part}: {len(kernels)} kernels, the published package has {len(before)}')
        require(all(files[n][:4] == b'\x03\x02\x23\x07' for n in kernels), f'{part}: not SPIR-V')
    print('RUNTIME_FILES', len(files), 'PUBLISHED', len(old), 'GONE', *sorted(old - set(files)))
    return files


def new_ini(old, new):
    # Independently reverse the two reviewed blocks and compare every byte of
    # the original published template, including comments and line order.
    original = old.replace(b'\r\n', b'\n')
    candidate = new.replace(b'\r\n', b'\n')
    require(original.count(b'; Product 2.1.20-lemmylevni') == 1, 'old product version')
    require(candidate.count(b'; Product 2.1.23-lemmylevni') == 1, 'new product version')
    require(candidate.count(b'ManualInputPolling=') == 0, 'obsolete Hotfix key in template')
    restored = candidate.replace(b'; Product 2.1.23-lemmylevni', b'; Product 2.1.20-lemmylevni')
    anchor = b'; Simulate waitable object event signals for FG swapchain\n'
    legacy = (b'; Use manual input polling instead of hooking WndProc\n'
              b'; Might help games which does not capture inputs properly\n'
              b'; As a downside it will not be able to block inputs when menu is open\n'
              b'; true or false - Default (auto) is false\nManualInputPolling=auto\n\n')
    require(restored.count(anchor) == 1 and original.count(legacy + anchor) == 1, 'Hotfix section')
    restored = restored.replace(anchor, legacy + anchor)
    current = (b'; switches without a restart. The optimized model fixes the layer layout. The layer keys remain readable\n'
               b'; for compatibility with older profiles.\n')
    before = (b'; switches without a restart. Its weights are made once from dlssnr.bin at its first use. OptimizedLayers: 0 Quality\n'
              b'; (no int4 layers), 1 Balanced, 2 Performance (also fixed attention on the first full-resolution layers), 3 Ultra\n'
              b'; Performance (more int4 layers, the fastest, the default).\n')
    require(restored.count(current) == 1 and original.count(before) == 1, 'layer documentation')
    require(restored.replace(current, before) == original, 'OptiScaler.ini: unreviewed bytes')


def from_ci(path, base):
    with zipfile.ZipFile(path) as ci:
        names = ci.namelist()
        require(len(names) == len({n.casefold() for n in names}), 'Ambiguous CI build')
        shaders = renodx217.ci_pair(ci, version="2.1.23")
        for name, published in (renodx217.PUBLISHED | renodx217.GIVEN).items():
            require(digest(shaders[name]) == published and shaders[name] == base.read(name), f'CI changed a published shader: {name}')
        files = {name: ci.read(name) for name in BASE}
        for name, data in files.items():
            old_dll = base.read(name)
            pe = int.from_bytes(data[60:64], 'little')
            require(data[:2] == b'MZ' and data[pe:pe+6] == b'PE\0\0\x64\x86', f'Invalid x64 build: {name}')
            for marker in NEW[name]:
                require(marker in data and marker not in old_dll, f'{name}: missing 2.1.23 marker, {marker!r}')
            for marker in KEPT[name]:
                require(marker in data and marker in old_dll, f'{name}: missing {marker!r}')
        for marker in GONE:
            require(all(marker not in data for data in files.values()), f'Removed marker: {marker!r}')
        files[full.layout222.RECEIPT] = ci.read(full.layout222.RECEIPT)
        require(digest(files[full.layout222.RECEIPT]) == full.layout222.PIN, 'retirement pin')
        for name in INSTALLER | {'kurulum/Recovery.ps1'}:
            files[name] = ci.read(name)
            folder = TOOLS if name.endswith('amd-presr.ps1') else TOOLS.parent / 'lemmylevni'
            require(files[name].replace(b'\r\n', b'\n') == (folder / Path(name).name).read_bytes().replace(b'\r\n', b'\n'), name)
        files['x86/OptiScalerDx9Host.exe'] = ci.read('x86/OptiScalerDx9Host.exe')
        host = files['x86/OptiScalerDx9Host.exe']
        offset = int.from_bytes(host[60:64], 'little')
        require(host[:2] == b'MZ' and host[offset:offset+6] == b'PE\0\0\x64\x86', 'x64 bridge host')
        for name in PROXIES:
            files[name] = ci.read(name)
            pe = int.from_bytes(files[name][60:64], 'little')
            require(files[name][pe:pe+6] == b'PE\0\0\x4c\x01', f'Not a 32-bit build: {name}')
        files[INI] = ci.read(INI)
        new_ini(base.read(INI), files[INI])
        rdna4_219.verify_files(names, ci.read)
        # The new runtime must run beside the published shaders: everything else CI made for it is the same bytes.
        # The published package holds identical shaders once, the installer writes the copies its index lists.
        old, copies, same, wrong = set(base.namelist()), full.aliases(base), 0, []
        for name in names:
            require(name not in full.RETIRED, f'obsolete CI file: {name}')
            if name in files or name == SUMS:
                continue
            source = name if name in old else copies.get(name)
            if source is None:
                wrong.append(f'CI made a file the published package does not have: {name}')
            elif ci.read(name) != base.read(source):
                wrong.append(f'CI file differs from the published one: {name}')
            else:
                same += 1
        network = {n for n in old | set(copies) if n.startswith('dlssnr-amd/')} - set(full.MODELS) - full.RETIRED
        wrong += [f'CI did not make a published network file: {n}' for n in sorted(network - set(names))]
        for line in wrong[:40]:
            print(line)
        require(not wrong, f'{len(wrong)} CI file(s) do not match the published package, first: {wrong[:1]}')
        require((INSTALLER | BRIDGE) <= old and same >= len(network), f'Only {same} CI files compared')
        print('CI_IDENTICAL_FILES', same, 'OF_THEM_COPIES', sum(n in copies for n in names))
    return files


def verify(base_path, ci_path, runtimes, out):
    require(digest(base_path.read_bytes()) == BASE_SHA, 'Wrong published 2.1.20 ZIP')
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(out) as final:
        names = set(base.namelist())
        require(digest(base.read(SUMS)) == LIST_SHA, 'Published manifest')
        for name, value in BASE.items():
            require(digest(base.read(name)) == value, f'Wrong published {name}')
        files = from_ci(ci_path, base)
        files.update(from_runtimes(runtimes, base))
        require(final.testzip() is None, 'Damaged package')
        check(final.namelist(), final.read)
        # The exact reviewed runtime inventory must match this build, including every shader.
        expected = {}
        for row in Path(__file__).with_name('delta223.tsv').read_text(encoding='utf8').splitlines():
            kind, value, name = row.split('\t')
            require(name not in expected and value == 'build' and kind in ('?', '~', '-', '+'), row)
            expected[name] = kind
        required = INSTALLER | set(BASE) | {SUMS, INI, SOURCE_LIST} | set(RUNTIMES)
        required |= kernel_changes().keys() - full.NEW_TILES
        optional = BRIDGE
        aliases = full.aliases(base)
        active_targets = set(aliases) - full.RETIRED
        require(len(active_targets) == 27, 'unexpected number of resolved shader dependencies')
        added = {'kurulum/Recovery.ps1', full.layout222.RECEIPT} | full.NEW_TILES | active_targets
        for target in active_targets:
            files[target] = base.read(aliases[target])
        removed = full.RETIRED & names
        require(expected == ({n: '~' for n in required} | {n: '?' for n in optional} |
                             {n: '+' for n in added} | {n: '-' for n in removed}), 'Invalid 2.1.23 delta list')
        actual = set(final.namelist())
        require(actual - names == added and names - actual == removed, f'Unexpected file list change: {sorted(names ^ actual)}')
        full.verify_layout(actual - {SUMS})
        changed = {n for n in actual if n in added or final.read(n) != base.read(n)}
        require(required <= changed <= set(expected),
                f'Unexpected or missing differences: {sorted((changed - set(expected)) | (required - changed))}')
        for name, data in files.items():
            require(final.read(name) == data, f'Does not match this CI build: {name}')
        for name in sorted(changed):
            require(name in files or name == SUMS, f'No source for {name}')
            print('DELTA', '~', name, digest(final.read(name)))
        print('PUBLISHED_IDENTICAL_FILES', len(actual)-len(changed), 'CHANGED', len(changed),
              'ADDED', len(actual-names), 'GONE', len(names-actual))



def download(copy, full_path):
    with zipfile.ZipFile(copy) as a, zipfile.ZipFile(full_path) as b:
        paths = [n for n in a.namelist() if not n.endswith('/')]
        require('KUR.bat' in paths and set(paths) == set(b.namelist()), 'Wrong download layout')
        require(a.read(SUMS) == b.read(SUMS), 'Manifest differs from tested ZIP')
        check(paths, a.read)
        print('PASS download verified against tested installer', digest(a.read(SUMS)))


def check(names, read):
    full.verify_layout(set(names) - {SUMS})
    require(digest(read(full.layout222.RECEIPT)) == full.layout222.PIN, 'retirement index changed')
    rdna4_219.verify_files(names, read)
    require(len(names) == len({n.casefold() for n in names}), "Ambiguous entry")
    listed = rows(read(SUMS))
    require(set(names) - {SUMS} == set(listed), 'SHA256SUMS.txt and the package list different files')
    wrong = [n for n in listed if digest(read(n)) != listed[n]]
    require(not wrong, f'{len(wrong)} damaged file(s), first {wrong[:1]}')
    require(all(listed.get(n) == v for n, v in (renodx217.PUBLISHED | renodx217.GIVEN).items()) and
            all(listed[n] != v for n, v in BASE.items()), 'Not the 2.1.23 package')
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
