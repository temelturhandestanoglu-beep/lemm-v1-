#!/usr/bin/env python3
"""Lemmylevni full installer: assemble it from the CI package and audit it against the previous full installer.

    lemmylevni-tam-paket.py assemble CI_ZIP PREVIOUS_TAM_ZIP OUT_ZIP [RUNTIMES_DIR]
    lemmylevni-tam-paket.py compare  PREVIOUS_TAM_ZIP NEW_TAM_ZIP OLD_VERSION NEW_VERSION REPORT_MD [UPSTREAM_INI_DIFF]

The CI package (tools/PACKAGE_RELEASE.ps1) refuses model weights. The full installer is that package plus the two
Mochizuki models, taken byte for byte from the previous full installer and checked against the SHA-256 values that
Kur.ps1 and ONAR.ps1 pin, and (RUNTIMES_DIR) the CI-built OpenFG / OpenSR runtimes with their licences. The two models stay out of git and the model-free build.
Only the full installer distributed for game tests contains them.

compare fails when:
- a model, a shader or any other file under dlssnr-amd/ differs from the previous full installer.
  LEMMY_217_CI_ZIP is this run's model-free ZIP and LEMMY_218_RUNTIMES its open-runtimes directory.
- a frame generation binary (OptiScaler/*fg*, *framegeneration*, *xell*) or any prebuilt OptiScaler/ dependency
  differs,
- OptiScaler.ini differs outside the reviewed version-specific edits - or, given UPSTREAM_INI_DIFF (the base's own INI moved to a
  new OpenNR: a file of "+[Section] Key" / "-[Section] Key" lines), loses a key that list does not remove or gains one it
  does not add,
- a required file is missing, a forbidden file is present, or the inner SHA256SUMS.txt does not verify.
"""
import hashlib
from pathlib import Path
import re
import sys
import zipfile
import rdna4_219
import renodx217
import layout222

MODELS = {
    'dlssnr-amd/dlssnr.bin': '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'dlssnr-amd/dlssnr-small.bin': '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
}
# Map the previous installer's components to the single-launcher package.
SCRIPTS = {
    'KUR.bat': 'KUR.bat',
    'Kur.ps1': 'kurulum/Kur.ps1',
    'Kaldir.ps1': 'kurulum/Kaldir.ps1',
    'ONAR.ps1': 'kurulum/ONAR.ps1',
    'Setup.ps1': 'kurulum/install-amd-presr.ps1',
    'Uninstall_OptiScaler_NR.ps1': 'kurulum/uninstall-amd-presr.ps1',
}
REQUIRED = [*SCRIPTS.values(), layout222.RECEIPT, 'OptiScaler.dll', 'OptiScaler.ini', 'MochizukiNrRuntime.dll',
            'OKU.md', 'Licenses/OpenNR_README.md', 'SHA256SUMS.txt',
            'x86/dxgi.dll', 'x86/d3d9.dll', 'x86/opengl32.dll', 'x86/OptiScalerDx9Host.exe',
            'Licenses/F5_LICENSE.txt', 'Licenses/Mochizuki-LICENSE.txt',
            'dlssnr-amd/shaders/renodx/renodx_v6_linearize.spv'] + list(MODELS)
# Required once the package carries them (LEMMYLEVNI_RUNTIMES=1): OpenFG and OpenSR, built from source in CI.
RUNTIME_FILES = ['OpenFgRuntime.dll', 'OpenSrRuntime.dll', 'Licenses/OpenFG_LICENSE.txt', 'Licenses/OpenSR_LICENSE.txt']
FORBIDDEN = re.compile(r'(?i)(^|/)([^/]*\.nrb(?:\.tmp)?|nvngx[^/]*\.dll|neuralhub[^/]*|dlssnr_amd_pass[^/]*\.dll|dlssnr_on_amd_weights\.bin|'
                       r'version(-[0-9.]+)?\.dll)$|(^|/)(?:aco-cache|dlssnr_amd_host|Daniel010|DanielMFG|lmxxf-modules[^/]*)/|(^|/)(?:Lmxxf|LmxFF|Daniel|NeuralHub|dlssnr_amd_host|Rdna2NrRuntime)[^/]*(?:/|$)')
FG = re.compile(r'(?i)(fg|framegeneration|xell|reflex|antilag)[^/]*\.dll$')
# Built in CI from this repository: expected to change between builds.
BUILT = re.compile(r'(?i)^(OptiScaler\.dll|MochizukiNrRuntime\.dll|x86/.*|'
                   r'SHA256SUMS\.txt|OKU\.md|README\.md)$')
# The installers and repair scripts of the previous full installer: equal, Kur.ps1 but for its version text.
# Scripts this version changes on purpose (LEMMYLEVNI_SCRIPTS_CHANGED, comma separated): reported, not refused.
import os as _os
CHANGED_SCRIPTS = {x.strip() for x in _os.environ.get('LEMMYLEVNI_SCRIPTS_CHANGED', '').split(',') if x.strip()}

# These four scripts implement rollback and ownership checks. Pin their exact reviewed contents
# for this upgrade in both the CI and publication comparisons, allowing Windows checkout EOLs.
INSTALLER_2110 = {
    'kurulum/Kur.ps1': 'a981318c57bd039c975d9ac91eb12963086ec7560bb603dfbb815d7559475853',
    'kurulum/Kaldir.ps1': '45b40deed0637c86e978664d730a42052d4ded49494e148288b44b6532f23948',
    'kurulum/install-amd-presr.ps1': '117bab4d5a3bf69825420913053faf4bb4239832b3c0c48ac3833c5631e3aac8',
    'kurulum/uninstall-amd-presr.ps1': '310678b18b28d88d32e17b5e97b747db0039b78cd5d50b65a21be5f173a028dd',
}


def reviewed_2110(target, data):
    return sha(data.replace(b'\r\n', b'\n')) == INSTALLER_2110.get(target)


def check_entry_points(names):
    launchers = [n for n in names if '/' not in n and n.lower().endswith(('.bat', '.cmd', '.ps1', '.exe'))]
    if launchers != ['KUR.bat'] or any(re.search(r'(?i)(?:^|/)setup\.(?:bat|exe|cmd|ps1)$', n) for n in names):
        raise ValueError(f'expected only KUR.bat, found {launchers}')
    for n in SCRIPTS.values():
        if n not in names:
            raise ValueError(f'missing installer component {n}')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def files(z):
    return {i.filename: i for i in z.infolist() if not i.filename.endswith('/')}


# Identical data files are represented once in the download. Never alias executable
# components, models or user settings. Both install paths expand to the original tree.
COPY_MAP = 'kurulum/nr-copies.txt'
COPY_PATH = re.compile(r'(?:aco|int4(?:-ultra|-performance)?)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:spv|bin)')


def aliases(z):
    if COPY_MAP not in z.namelist():
        return {}
    data = z.read(COPY_MAP)
    if sha(data).encode() not in z.read('kurulum/NrCopies.ps1'):
        raise ValueError('wrong NR copy index')
    out, names = {}, set(z.namelist())
    for line in data.decode('ascii').splitlines():
        h, src, dst = line.split('\t')
        if not COPY_PATH.fullmatch(src) or not COPY_PATH.fullmatch(dst):
            raise ValueError('invalid NR copy path')
        src, dst = 'dlssnr-amd/' + src, 'dlssnr-amd/' + dst
        if src not in names or dst in names or dst in out or sha(z.read(src)) != h:
            raise ValueError('invalid NR copy mapping')
        out[dst] = src
    if len(out) != 863:
        raise ValueError('incomplete NR copy index')
    return out


# Expanded 2.1.21 tree minus retired payloads, plus four K input tiles and the migration index.
LAYOUT_222 = 'd68d7971059346bb1c280c311a6a7ef7092786e9b884007a9cc89ff1a586bfba'
NEW_TILES = layout222.TILES
RETIRED = layout222.OLD | set(layout222.retired())


def verify_layout(names):
    if sha('\n'.join(sorted(names)).encode('ascii')) != LAYOUT_222:
        raise ValueError('installed file list changed against the reviewed 2.1.22 layout')


def assemble(ci_zip, old_zip, out_zip, runtimes=None):
    with zipfile.ZipFile(old_zip) as old:
        models = {}
        for name, want in MODELS.items():
            data = old.read(name)
            if sha(data) != want:
                sys.exit(f'{name}: previous full installer has {sha(data)}, expected {want}')
            models[name] = data
    with zipfile.ZipFile(ci_zip) as ci, zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        names = files(ci)
        clash = [n for n in names if n in MODELS or FORBIDDEN.search(n)]
        if clash:
            sys.exit(f'CI package already holds {clash}: PACKAGE_RELEASE.ps1 must refuse models')
        # This checkout builds 2.1.22. A missing, stale or edited guide cannot turn verification off.
        renodx217.ci_pair(ci)
        rdna4_219.verify_files(names, ci.read)
        contents = {n: ci.read(n) for n in names if n != 'SHA256SUMS.txt'}
        contents.update(models)
        if runtimes:
            import os
            for base, _, names in os.walk(runtimes):
                for n in names:
                    full = os.path.join(base, n)
                    rel = os.path.relpath(full, runtimes).replace(os.sep, '/')
                    if FORBIDDEN.search(rel):
                        sys.exit(f'runtimes hold a forbidden file: {rel}')
                    if rel in contents:
                        sys.exit(f'runtimes would replace a package file: {rel}')
                    contents[rel] = open(full, 'rb').read()
        if sha(contents[layout222.RECEIPT]) != layout222.PIN:
            raise ValueError('unreviewed retirement list')
        check_entry_points(contents)
        verify_layout(contents)
        if LAYOUT_222.encode() not in contents['kurulum/Recovery.ps1']:
            raise ValueError('installer layout mismatch')
        sums = ''.join(f'{sha(contents[n]).upper()} *{n}\n' for n in sorted(contents))
        contents['SHA256SUMS.txt'] = sums.encode('utf-8')
        for n in sorted(contents):
            out.writestr(n, contents[n])
    print(f'{out_zip}: {len(contents)} files, models {", ".join(MODELS)} added' + (f', runtimes from {runtimes}' if runtimes else ''))


def ini_keys(text):
    keys, sec = set(), ''
    for line in text.splitlines():
        t = line.strip()
        if t.startswith('[') and t.endswith(']'):
            sec = t
        elif t and not t.startswith(';') and '=' in t:
            keys.add(f'{sec} {t.split("=", 1)[0].strip()}')
    return keys


def check_runtimes(old, new, added, removed, problems):
    # The full file list is the pinned previous installer, minus the old open runtimes,
    # plus the exact open-runtimes artifact and the named new programs.
    folder = _os.environ.get('LEMMY_218_RUNTIMES')
    if not folder or not Path(folder).is_dir() or _os.environ.get('LEMMYLEVNI_RUNTIMES') != '1':
        raise ValueError('2.1.22 requires LEMMY_218_RUNTIMES and LEMMYLEVNI_RUNTIMES=1')
    root = Path(folder)
    outputs = {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}

    documents = {f'Licenses/{project}_{name}.md' for project in ('OpenFG', 'OpenSR')
                 for name in ('THIRD_PARTY', 'THEAUTOMATIC-PERMISSION', 'MIT-PERMISSION')}
    required = set(RUNTIME_FILES) | documents | {'Licenses/OpenFG_OpenSR_KAYNAK.txt', 'Licenses/OpenSR_runtime_THIRD_PARTY.md'}

    def runtime(n):
        return n in required or n.startswith(('openfg/', 'opensr/'))

    prior = {n for n in old.namelist() if runtime(n)}
    if not required <= set(outputs) or not all(runtime(n) for n in outputs):
        problems.append('unexpected open-runtimes artifact contents')
    if set(added) != NEW_TILES | {'kurulum/Recovery.ps1', layout222.RECEIPT} or set(removed) != RETIRED or set(outputs) != prior | NEW_TILES:
        problems.append(f'installed file list changed: {added=} {removed=}')
    names = set(new.namelist())
    for name, path in outputs.items():
        if name not in names or new.read(name) != path.read_bytes():
            problems.append(f'differs from open-runtimes: {name}')
    return set(outputs)


def check_fast_build(new, changed, problems, current, previous, runtimes):
    # The Windows build checks the actual exports with dumpbin. Also reject stale or unpaired
    # DLLs in the assembled ZIP, even when the inner SHA256SUMS was regenerated.
    markers = {
        'OptiScaler.dll': (b'Automatic NR continuity protection', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
        'MochizukiNrRuntime.dll': (b'LEMMY_217_ADAPTIVE_VRAM', b'Mochizuki v0.1.2-alpha-hotfix abefa733'),
    }
    allowed = set(markers) | runtimes | {
        'x86/dxgi.dll', 'x86/d3d9.dll', 'x86/opengl32.dll', 'x86/OptiScalerDx9Host.exe',
        'OptiScaler.ini', 'SHA256SUMS.txt', 'OKU.md',
    } | set(SCRIPTS.values())
    for name in sorted(set(changed) - allowed):
        problems.append(f'unexpected {current} change: {name}')
    renodx217.check_full(new, problems, current)
    try:
        rdna4_219.verify_files(new.namelist(), new.read)
    except (ValueError, KeyError) as exc:
        problems.append(str(exc))
    for name, required in markers.items():
        if name not in changed:
            problems.append(f'stale {previous} binary: {name}')
        body = new.read(name)
        offset = int.from_bytes(body[60:64], 'little')
        if body[:2] != b'MZ' or body[offset:offset+6] != b'PE\0\0\x64\x86':
            problems.append(f'not an x64 PE: {name}')
        if any(key not in body for key in required):
            problems.append(f'missing {current} build marker in {name}')
        for symbol in (b'GetApi', b'DestroyAtExit', b'CanKeep', b'HoldPresentGrid', b'HoldGridTyped',
                       b'HoldGridFrame', b'RetireOnQueue', b'GetFrameOrigin'):
            if b'MochizukiNr' + symbol not in body:
                problems.append(f'missing paired API in {name}: MochizukiNr{symbol.decode()}')
    if new.read('OKU.md').decode('utf-8-sig').splitlines()[:1] != [f'# Lemmylevni {current}']:
        problems.append(f'wrong {current} installer guide')


def installer_ini_222(published):
    """Exact forward projection from the approved installer, never from the candidate."""
    text = published.replace('\r\n', '\n')
    edits = (
        ('; Product 2.1.19-lemmylevni - Mochizuki Vulkan NR.\n',
         '; Product 2.1.22-lemmylevni - Mochizuki Vulkan NR.\n'),
        ("""ResizeReleasedSwapchain=auto

; Use manual input polling instead of hooking WndProc
; Might help games which does not capture inputs properly
; As a downside it will not be able to block inputs when menu is open
; true or false - Default (auto) is false
ManualInputPolling=auto

; Simulate waitable object event signals for FG swapchain
""", """ResizeReleasedSwapchain=auto

; Simulate waitable object event signals for FG swapchain
"""),
        ("""; switches without a restart. Its weights are made once from dlssnr.bin at its first use. OptimizedLayers: 0 Quality
; (no int4 layers), 1 Balanced, 2 Performance (also fixed attention on the first full-resolution layers), 3 Ultra
; Performance (more int4 layers, the fastest, the default).
MochizukiAco=true
""", """; switches without a restart. The optimized model fixes the layer layout. The layer keys remain readable
; for compatibility with older profiles.
MochizukiAco=true
"""),
    )
    for before, after in edits:
        if text.count(before) != 1:
            raise ValueError('unrecognized 2.1.19 installer INI context')
        text = text.replace(before, after)
    return text


def compare(old_zip, new_zip, old_ver, new_ver, report, upstream_ini=None):
    problems, lines = [], []
    with zipfile.ZipFile(old_zip) as old, zipfile.ZipFile(new_zip) as new:
        a, b = files(old), files(new)
        check_entry_points(b)
        for n in REQUIRED + (RUNTIME_FILES if _os.environ.get('LEMMYLEVNI_RUNTIMES') == '1' else []):
            if n not in b:
                problems.append(f'missing: {n}')
        for n in b:
            if FORBIDDEN.search(n):
                problems.append(f'forbidden: {n}')
        reuse = [n for n in b if n.startswith('dlssnr-amd/shaders/frame-reuse/') and n.endswith('.spv')]
        if len(reuse) != 32:
            problems.append(f'{len(reuse)} Frame Reuse shaders, expected 32')
        dll = new.read('MochizukiNrRuntime.dll')
        if dll[:2] != b'MZ' or dll[dll.find(b'PE\0\0') + 4:dll.find(b'PE\0\0') + 6] != b'\x64\x86':
            problems.append('MochizukiNrRuntime.dll is not an x64 PE')
        for n, want in MODELS.items():
            if n in b and sha(new.read(n)) != want:
                problems.append(f'{n}: wrong model')
        # Inner checksum list.
        listed = {}
        for row in new.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            h, _, p = row.partition(' *')
            if p in listed or not re.fullmatch('[a-fA-F0-9]{64}', h):
                problems.append(f'invalid or duplicate manifest row: {p}')
            listed[p] = h.lower()
        for n in b:
            if n != 'SHA256SUMS.txt' and listed.get(n) != sha(new.read(n)):
                problems.append(f'SHA256SUMS.txt does not verify {n}')
        if set(listed) != set(b) - {'SHA256SUMS.txt'}:
            problems.append('SHA256SUMS.txt lists files the ZIP does not hold')
        # The outer ZIP and its hash manifest were checked above. Compare the full
        # installed data byte for byte as well, even if only one ZIP uses sharing.
        packed_count = len(b)
        old_map, new_map = aliases(old), aliases(new)
        a.update(old_map)
        b.update(new_map)
        added = sorted(set(b) - set(a))
        removed = sorted(set(a) - set(b))
        same, changed = [], []
        for n in sorted(set(a) & set(b)):
            (same if old.read(old_map.get(n, n)) == new.read(new_map.get(n, n)) else changed).append(n)
        upgrade_2122 = (old_ver, new_ver) == ('2.1.19-lemmylevni', '2.1.22-lemmylevni')
        if (new_ver.startswith('2.1.22') or 'kurulum/Recovery.ps1' in b or renodx217.own(b)) and not upgrade_2122:
            problems.append('2.1.22 requires comparison against 2.1.19')
        runtimes = check_runtimes(old, new, added, removed, problems) if upgrade_2122 else set()
        for n in changed:
            if n in runtimes:
                continue  # Every byte was compared to the build of the open runtimes.
            if n.startswith('dlssnr-amd/'):
                problems.append(f'dlssnr-amd changed: {n}')
            elif n in RUNTIME_FILES and _os.environ.get('LEMMYLEVNI_RUNTIMES') == '1':
                pass   # OpenFG / OpenSR: rebuilt by CI from the pinned source commit each run, never byte-identical
            elif FG.search(n):
                problems.append(f'frame generation binary changed: {n}')
            elif n.startswith('OptiScaler/') and not BUILT.match(n):
                problems.append(f'prebuilt dependency changed: {n}')
        for n in removed:
            if (n.startswith('dlssnr-amd/') or FG.search(n)) and not (upgrade_2122 and n in RETIRED):
                problems.append(f'removed: {n}')
        short_old, short_new = old_ver.split('-')[0], new_ver.split('-')[0]
        upgrade_2110 = (old_ver, new_ver) == ('2.1.9-lemmylevni', '2.1.10-lemmylevni')
        upgrade_2111 = (old_ver, new_ver) == ('2.1.10-lemmylevni', '2.1.11-lemmylevni')
        upgrade_2112 = (old_ver, new_ver) == ('2.1.11-lemmylevni', '2.1.12-lemmylevni')
        upgrade_2113 = (old_ver, new_ver) == ('2.1.12-lemmylevni', '2.1.13-lemmylevni')
        upgrade_2114 = (old_ver, new_ver) == ('2.1.13-lemmylevni', '2.1.14-lemmylevni')
        upgrade_2115 = (old_ver, new_ver) == ('2.1.14-lemmylevni', '2.1.15-lemmylevni')
        upgrade_2116 = (old_ver, new_ver) == ('2.1.15-lemmylevni', '2.1.16-lemmylevni')
        same_files = upgrade_2111 or upgrade_2112 or upgrade_2113 or upgrade_2114 or upgrade_2115 or upgrade_2116
        if upgrade_2122:
            recovery = Path(__file__).resolve().parents[1] / 'lemmylevni/Recovery.ps1'
            if ('kurulum/Recovery.ps1' not in b or
                    new.read('kurulum/Recovery.ps1').replace(b'\r\n', b'\n') != recovery.read_bytes().replace(b'\r\n', b'\n')):
                problems.append('installer recovery script differs from reviewed source')
            check_fast_build(new, changed, problems, short_new, short_old, runtimes)
        if same_files and (added or removed):
            problems.append(f'installed file list changed: {added=} {removed=}')
        if upgrade_2110:
            for n in added:
                if n.casefold().startswith('dlssnr-amd/') or FG.search(n):
                    problems.append(f'unexpected NR or frame generation file: {n}')
        scripts_changed = []
        for n, target in SCRIPTS.items():
            previous = target if target in a else n
            if upgrade_2122:
                # The six installer entry points now include reviewed fixes. Check every line
                # against this checkout independently of the ZIP's own regenerated manifest.
                folder = 'tools' if target.endswith('-amd-presr.ps1') else 'lemmylevni'
                source = Path(__file__).resolve().parents[1] / folder / Path(target).name
                if (previous not in a or target not in b or
                        new.read(target).replace(b'\r\n', b'\n') != source.read_bytes().replace(b'\r\n', b'\n')):
                    problems.append(f'installer script differs from reviewed source: {n}')
                elif new.read(target) != old.read(previous):
                    scripts_changed.append(target)
                continue
            if upgrade_2110 and target in INSTALLER_2110:
                if previous not in a or target not in b or not reviewed_2110(target, new.read(target)):
                    problems.append(f'installer script missing or not the reviewed 2.1.10 revision: {target}')
                else:
                    scripts_changed.append(target)
                continue
            if previous in a and target in b:
                was = old.read(previous).replace(f'Lemmylevni {short_old} '.encode(), f'Lemmylevni {short_new} '.encode())
                # The single launcher and its menu also print the version at end of title or inside quotes.
                # Match just these two literal banners. All executable statements still compare byte for byte.
                if n == 'KUR.bat':
                    was = re.sub(rb'(?m)^title Lemmylevni ' + re.escape(short_old.encode()) + rb'(?=\r?$)',
                                 b'title Lemmylevni ' + short_new.encode(), was)
                elif n == 'Kur.ps1':
                    was = was.replace(f"Yaz 'Lemmylevni {short_old}' 'Cyan'".encode(),
                                      f"Yaz 'Lemmylevni {short_new}' 'Cyan'".encode())
                if upstream_ini:   # (the base moved to OpenNR 0.7.2: the installer's banner says so)
                    was = was.replace('(OpenNR v0.7.1 tabanı)'.encode(), '(OpenNR v0.7.2 tabanı)'.encode())
                if was != new.read(target):
                    if not (upgrade_2110 or same_files or upgrade_2122) and \
                            n in CHANGED_SCRIPTS:
                        scripts_changed.append(target)
                    else:
                        problems.append(f'installer script differs from the previous full installer: {n}')
        published_ini = old.read('OptiScaler.ini').decode('utf-8')
        ini_old_text = installer_ini_222(published_ini) if upgrade_2122 else published_ini.replace(old_ver, new_ver)
        ini_new_text = new.read('OptiScaler.ini').decode('utf-8')
        exact_ini = ini_old_text.replace('\r\n', '\n') == ini_new_text.replace('\r\n', '\n')
        if upgrade_2110 or same_files or upgrade_2122:
            if not exact_ini or new_ver not in ini_new_text:
                problems.append(f'{new_ver} must preserve the complete {old_ver} INI except for reviewed edits')
            if upgrade_2122:
                if layout222.RECEIPT not in b or sha(new.read(layout222.RECEIPT)) != layout222.PIN:
                    problems.append('installer retirement list changed')
                for path, expected in layout222.retired().items():
                    if path not in a or sha(old.read(old_map.get(path, path))) != expected:
                        problems.append('unverified retirement: ' + path)
            elif old.read('kurulum/NrCopies.ps1') != new.read('kurulum/NrCopies.ps1'):
                problems.append('installer script changed: NrCopies.ps1')
        ini_added, ini_removed = [], []
        if upstream_ini:
            allowed = {l[1:].strip() for l in open(upstream_ini, encoding='utf-8') if l[:1] in '+-'}
            ka, kb = ini_keys(ini_old_text), ini_keys(ini_new_text)
            ini_removed, ini_added = sorted(ka - kb), sorted(kb - ka)
            for k in ini_removed + ini_added:
                if k not in allowed:
                    problems.append(f'OptiScaler.ini key {"removed" if k in ka else "added"} not by OpenNR: {k}')
        ini_old, ini_new = ini_old_text, ini_new_text
        # The previous release carried settings for retired engines. Compare the remaining
        # sections and keys as ordered lines, including every active FG and latency value.
        def active_ini(text):
            keep, sec = [], ''
            for raw in text.splitlines():
                line = raw.strip()
                if not line or line.startswith(';'):
                    continue
                if line.startswith('['):
                    sec = line
                if sec == '[DlssNr]' and re.match(
                    r'^(?:DanielNr\w+|Lmxxf\w+|Amd(?:ModelScale|DynamicScale|DynamicTargetFps|Encoding|'
                    r'EffectStrength|Style|ToneLift|UseGameExposure|EveryFrame|FixedSeed|Slots|GraphicsWait|'
                    r'NeuralLighting(?:Strength)?|StabilizerStrength|StabilizerThreshold)|'
                    r'Reno(?:Composition|Intensity|Guard|Colour|ChromaClamp|Pedestal))=', line):
                    continue
                if sec == '[DlssNr]' and line == 'MochizukiContinuity=false':
                    continue
                if sec == '[DlssNr]' and line == 'NrBackend=daniel':
                    line = 'NrBackend=mochizuki'
                keep.append(line)
            return keep
        if 'NrBackend=mochizuki' not in ini_new.splitlines() or re.search(r'(?im)^(?:lmxxf|daniel|hostfg|hostcompute)', ini_new):
            problems.append('unexpected NR defaults')
        expected = 'auto' if upgrade_2122 else 'false'
        if re.findall(r'(?im)^\s*MochizukiContinuity\s*=\s*([^\r\n]*)', ini_new) != [expected]:
            problems.append(f'continuity must be {expected}')
        for dll in ('OptiScaler.dll', 'MochizukiNrRuntime.dll'):
            body = new.read(dll).lower()
            for marker in ('lmxxfnr', 'lmxxf-modules', 'neuralhub', 'daniel010', 'dlssnr_amd_pass', 'dlssnr_amd_host'):
                if marker.encode() in body or marker.encode('utf-16le') in body:
                    problems.append(f'unexpected runtime reference in {dll}: {marker}')
            if b'mochizukinrcankeep' not in body:
                problems.append(f'not a paired continuity build: {dll}')
        if not upstream_ini and active_ini(ini_old) != active_ini(ini_new):
            problems.append('OptiScaler.ini differs from the previous full installer beyond reviewed edits')
        dl = [n for n in b if n.startswith('dlssnr-amd/')]
        fg = sorted(n for n in b if FG.search(n) and n not in RUNTIME_FILES)
        lines += [
            f'- ZIP içinde {packed_count} dosya. {len(new_map)} kopya kurulum sırasında oluşturulur.',
            f'- Dosya: {len(a)} -> {len(b)}; aynı {len(same)}, değişen {len(changed)}, eklenen {len(added)}, çıkan {len(removed)}',
            (f'- `dlssnr-amd/`: {len(dl)} dosya, korunan içerikler öncekiyle birebir aynı: '
             f'{"evet" if not [n for n in changed if n.startswith("dlssnr-amd/")] else "HAYIR"} '
             f'(iki model, {len(reuse)} Frame Reuse shader, ağ/RenoDX shader, ACO kayıtları)'),
            f'- Kare üretimi dosyaları ({len(fg)}) birebir aynı: '
            f'{"evet" if not [n for n in changed if n in fg] else "HAYIR"}: ' + ', '.join(f'`{n}`' for n in fg),
            *([f'- OpenFG / OpenSR runtime: CI sabit kaynak commit\'inden yeniden derledi; bayt olarak '
               f'{"aynı" if not [n for n in changed if n in RUNTIME_FILES] else "farklı (derleme tekrarlanabilir değil)"}']
              if _os.environ.get('LEMMYLEVNI_RUNTIMES') == '1' else []),
            (f'- `OptiScaler.ini`: OpenNR 0.7.2 ile gelen anahtarlar eklendi ({", ".join(ini_added) or "yok"}), kaldırılanlar '
             f'({", ".join(ini_removed) or "yok"}); başka anahtar değişmedi'
             if upstream_ini else
             f'- `OptiScaler.ini` sürümü, kullanılmayan ManualInputPolling satırı ve katman açıklaması dışında aynı mı? {"Evet" if exact_ini else "Hayır"}.'
             if upgrade_2122 else
             f'- `OptiScaler.ini` etkin ayarları korunuyor: {"evet" if active_ini(ini_old) == active_ini(ini_new) else "HAYIR"}'),
            f'- Tek giriş KUR.bat. Kurulum bileşenleri ({len(SCRIPTS)}) izin verilen değişikliklere uygun: '
            f'{"evet" if not [p for p in problems if p.startswith("installer script")] else "HAYIR"}'
            + (f' (bilerek değişenler: {", ".join(f"`{n}`" for n in scripts_changed)})' if scripts_changed else ''),
            '- Değişenler: ' + (', '.join(f'`{n}`' for n in changed) or 'yok'),
            '- Eklenenler: ' + (', '.join(f'`{n}`' for n in added) or 'yok'),
            '- Çıkanlar: ' + (', '.join(f'`{n}`' for n in removed) or 'yok'),
        ]
    text = '\n'.join(lines) + '\n'
    if problems:
        text += '\nSORUNLAR:\n' + '\n'.join(f'- {p}' for p in problems) + '\n'
    open(report, 'w', encoding='utf-8').write(text)
    print(text)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) in (5, 6) and sys.argv[1] == 'assemble':
        assemble(*sys.argv[2:])
    elif len(sys.argv) in (7, 8) and sys.argv[1] == 'compare':
        sys.exit(compare(*sys.argv[2:]))
    else:
        sys.exit(__doc__)
