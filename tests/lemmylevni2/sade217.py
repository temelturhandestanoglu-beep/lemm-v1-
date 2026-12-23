"""Make the 2.1.17 test package with Sade and the tone and colour match: the published 2.1.17 + Extrapolation installer with
two tested DLLs replaced and Sade's two shaders added. Every other file stays byte for byte the published one. Not a release.

  python sade217.py PUBLISHED_ZIP CI_ZIP OUT_ZIP [GLSLANG]    make it and check every entry. With GLSLANG the test's two
                                                shaders are compiled from this checkout, not taken from CI_ZIP: for an
                                                earlier build of the same DLL sources
  python sade217.py --folder FOLDER                 check an extracted or downloaded copy against its SHA256SUMS.txt
"""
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
AFTER = 'dlssnr-amd/shaders/renodx/renodx_il_pp.spv'
# What only the test's builds hold, and what both of them must still hold.
NEW = {
    'OptiScaler.dll': (b'MochizukiRenoFastSade',
                       b'Real passes\0Shared Fast 2 Pass\0Fast extrapolation\0Plain Fast 2 Pass (test)\0',
                       # 23 Dec 2026, the owner: both tests in one package. The match is in this DLL alone (ToneMatch.h).
                       b'Takes back the average shift NR makes in light and colour',
                       'NR\'nin ışıkta ve renkte bölge bölge'.encode()),
    'MochizukiNrRuntime.dll': (b'il_sade_ga', b'Fast 2 display rule: %s'),
}
GONE = (b'Corrects only a constant RGB shift that is safe across the whole frame.',)   # the rule the match replaces
KEPT = {
    'OptiScaler.dll': (b'MochizukiRenoFastUseExtrapolation', b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin',
                       b'MochizukiNrCanKeep', b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue',
                       b'MochizukiNrDestroyAtExit', b'LemmyLevelMatch', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
    'MochizukiNrRuntime.dll': (b'MochizukiNrGetApi', b'MochizukiNrGetFrameOrigin', b'MochizukiNrCanKeep',
                               b'MochizukiNrHoldPresentGrid', b'MochizukiNrRetireOnQueue', b'MochizukiNrDestroyAtExit',
                               b'LEMMY_217_ADAPTIVE_VRAM'),
}
# Built again by CI with new timestamps. The package keeps the published copies, so they are not compared.
REBUILT = {'x86/OptiScalerDx9Host.exe', 'x86/d3d9.dll', 'x86/dxgi.dll', 'x86/opengl32.dll'}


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


def from_ci(path, base, compiler=None):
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
                require(marker in data and marker not in base.read(name), f'{name}: not a Sade test build, {marker!r}')
            for marker in KEPT[name]:
                require(marker in data, f'{name}: missing {marker!r}')
        for marker in GONE:
            require(marker not in files['OptiScaler.dll'], f'The old colour rule is still there: {marker!r}')
        if compiler:
            fresh = renodx217.compile_fresh(compiler)
            require(all(fresh[n] == shaders[n] for n in renodx217.PAIR), 'This glslang does not make the CI shaders')
            shaders |= {n: fresh[n] for n in renodx217.SADE}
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


def make(base_path, ci_path, out, compiler=None):
    require(digest(base_path.read_bytes()) == BASE_SHA, 'Wrong published 2.1.17 + Extrapolation ZIP')
    with zipfile.ZipFile(base_path) as base:
        names = base.namelist()
        manifest = base.read(SUMS)
        require(digest(manifest) == LIST_SHA and len(names) == len({n.casefold() for n in names}), 'Wrong published contents')
        for name, value in BASE.items():
            require(digest(base.read(name)) == value, f'Wrong published {name}')
        files = from_ci(ci_path, base, compiler)
        added = sorted(set(files) - set(names))
        require(added == sorted(renodx217.SADE) and set(files) - set(added) == set(BASE), 'Unexpected package change')
        listed = rows(manifest)
        listed.update({name: digest(data) for name, data in files.items()})
        # The published manifest is sorted by name, in the same format.
        new_manifest = ''.join(f'{listed[n].upper()} *{n}\n' for n in sorted(listed)).encode()
        before = {line for line in manifest.splitlines() if line.partition(b' *')[2].decode() not in files}
        require(before <= set(new_manifest.splitlines()) and len(listed) == len(names) - 1 + len(added), 'Manifest changed')
        order = list(names)
        order[order.index(AFTER)+1:order.index(AFTER)+1] = added
        with zipfile.ZipFile(out, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for name in order:
                dst.writestr(name, new_manifest if name == SUMS else files.get(name) or base.read(name))
        with zipfile.ZipFile(out) as final:
            require(final.namelist() == order and final.testzip() is None, 'Damaged package')
            changed = [n for n in names if final.read(n) != base.read(n)]
            require(set(changed) == set(BASE) | {SUMS}, f'Unexpected change {changed}')
            check(final.namelist(), final.read)
        print('PUBLISHED_IDENTICAL_FILES', len(names) - len(changed), 'CHANGED', *sorted(changed), 'ADDED', *added)
        for name in sorted(files):
            print('SADE_FILE', name, digest(files[name]))
        print('SADE_MANIFEST_SHA256', digest(new_manifest))


def check(names, read):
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
    elif len(sys.argv) in (4, 5):
        make(*(Path(x) for x in sys.argv[1:4]), *(sys.argv[4:]))
    else:
        sys.exit(__doc__)
