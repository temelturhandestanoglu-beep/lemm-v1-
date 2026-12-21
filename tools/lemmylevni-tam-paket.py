#!/usr/bin/env python3
"""Lemmylevni full installer: assemble it from the CI package and audit it against the previous full installer.

    lemmylevni-tam-paket.py assemble CI_ZIP PREVIOUS_TAM_ZIP OUT_ZIP [RUNTIMES_DIR]
    lemmylevni-tam-paket.py compare  PREVIOUS_TAM_ZIP NEW_TAM_ZIP OLD_VERSION NEW_VERSION REPORT_MD [UPSTREAM_INI_DIFF]

The CI package (tools/PACKAGE_RELEASE.ps1) refuses model weights. The full installer is that package plus the two
Mochizuki models, taken byte for byte from the previous full installer and checked against the SHA-256 values that
Kur.ps1 and ONAR.ps1 pin, and (RUNTIMES_DIR) the CI-built OpenFG / OpenSR runtimes with their licences. The models are never in git and never in a CI artifact; this runs inside the job that
uploads the draft.

compare fails when:
- a model, a shader or any other file under dlssnr-amd/ differs from the previous full installer except for
  the three reviewed shaders during 2.1.16 -> 2.1.17 and the two Interleaved variants for the Fast candidate.
  Set LEMMY_217_CI_ZIP to the original model-free CI package of the candidate version.
- a frame generation binary or prebuilt dependency differs, except for the reviewed AMD wrapper
  compiled in CI and checked against the nine required named exports,
- OptiScaler.ini differs other than the product version (2.1.17 changes the clean continuity default
  and its comment, 2.2 adds two opt-in HUD settings) - or, given UPSTREAM_INI_DIFF (the base's own INI moved to a
  new OpenNR: a file of "+[Section] Key" / "-[Section] Key" lines), loses a key that list does not remove or gains one it
  does not add,
- a required file is missing, a forbidden file is present, or the inner SHA256SUMS.txt does not verify.
"""
import hashlib
import re
import struct
import sys
import zipfile
import renodx217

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
REQUIRED = [*SCRIPTS.values(), 'kurulum/NrCopies.ps1', 'kurulum/nr-copies.txt', 'OptiScaler.dll', 'OptiScaler.ini', 'MochizukiNrRuntime.dll',
            'OKU.md', 'Licenses/OpenNR_README.md', 'SHA256SUMS.txt',
            'x86/dxgi.dll', 'x86/d3d9.dll', 'x86/opengl32.dll', 'x86/OptiScalerDx9Host.exe',
            'Licenses/F5_LICENSE.txt', 'Licenses/Mochizuki-LICENSE.txt',
            'dlssnr-amd/shaders/renodx/renodx_v6_linearize.spv'] + list(MODELS)
# Required once the package carries them (LEMMYLEVNI_RUNTIMES=1): OpenFG and OpenSR, built from source in CI.
RUNTIME_FILES = ['OpenFgRuntime.dll', 'OpenSrRuntime.dll', 'Licenses/OpenFG_LICENSE.txt', 'Licenses/OpenSR_LICENSE.txt']
FORBIDDEN = re.compile(r'(?i)(^|/)(nvngx[^/]*\.dll|neuralhub[^/]*|dlssnr_amd_pass[^/]*\.dll|dlssnr_on_amd_weights\.bin|'
                       r'version(-[0-9.]+)?\.dll)$|(^|/)(?:dlssnr_amd_host|Daniel010|DanielMFG|lmxxf-modules[^/]*)/|(^|/)(?:Lmxxf|LmxFF|Daniel|NeuralHub|dlssnr_amd_host|Rdna2NrRuntime)[^/]*(?:/|$)')
FG = re.compile(r'(?i)(fg|framegeneration|xell|reflex|antilag)[^/]*\.dll$')
# Built in CI from this repository: expected to change between builds.
BUILT = re.compile(r'(?i)^(OptiScaler\.dll|MochizukiNrRuntime\.dll|x86/.*|'
                   r'SHA256SUMS\.txt|OKU\.md|README\.md)$')
# The installers and repair scripts of the previous full installer: equal, Kur.ps1 but for its version text.
# Scripts this version changes on purpose (LEMMYLEVNI_SCRIPTS_CHANGED, comma separated): reported, not refused.
import os as _os
CHANGED_SCRIPTS = {x.strip() for x in _os.environ.get('LEMMYLEVNI_SCRIPTS_CHANGED', '').split(',') if x.strip()}

UPGRADE22 = ('2.1.17-lemmylevni', '2.2-lemmylevni')
UPGRADE221 = ('2.2-lemmylevni', '2.2.1-lemmylevni')
UPGRADE222 = ('2.2.1-lemmylevni', '2.2.2-lemmylevni')
CONTROL_API222 = ('LemmyAmdRead222',)
NOTICE_SHA_FAST221 = '1d944148f8b04a5fabbdcb046d779bbf2c9cbad975f048d827c9f87cd57c8347'
NOTICE_SHA_FAST22 = 'd02a4042aa50d8c08b782a6b1ddd862d1f3d0b8a786057ff40d24eab32eda80a'
NOTICE_SHA222 = '2b4bf32a18b117c5076cef034f11fea8af2d36649cc97be35646c8941598d6d2'
NOTICE_SHA221 = 'cc3a35a94736ba75e62410ead5a67adc85b09f469a5126a587eab2facdc664ca'
# LF-normalized digests from the published 2.2 ZIP. Preserve historical checks
# even after its installer and notice have been superseded in this source tree.
INSTALLER22 = {
    'kurulum/Kur.ps1': 'cb6d470ab2baf2cd898e10476b6cf86576ea2957fe09a0396438fa67cc7b4447',
    'kurulum/uninstall-amd-presr.ps1': '4b47fee9c5dccb7a18a87767f856816491b995b96ede77a6134b59d7c90c4ca0',
}
NOTICE_SHA22 = '47421ae0c0a5f36dce754a89be1760e2b74aa04ac7996234397d117bcc7a1de1'
INSTALLER221 = {
    'kurulum/Kur.ps1': '7b97a1dc0908579932b252a6459e5ad1bd2931c5df98cc1a308234177480b754',
    'kurulum/install-amd-presr.ps1': 'eec6cb32f84b86d9743513c0de22417a5af35ecca3c3d3e1934c5139e597fd30',
}
INSTALLER222 = {
    'kurulum/Kur.ps1': '715b258772f913a19887a27275a821ae574e2e26eee4bbce59b63cb9bb16191d',
    'kurulum/install-amd-presr.ps1': INSTALLER221['kurulum/install-amd-presr.ps1'],
}
INSTALLER_FAST22 = {
    'kurulum/uninstall-amd-presr.ps1': INSTALLER22['kurulum/uninstall-amd-presr.ps1'],
    'kurulum/Kur.ps1': '121b741f13063540332f4e6766d7167b604efccfbf9bae4f2534a9b0ba2fa351',
    'kurulum/install-amd-presr.ps1': INSTALLER221['kurulum/install-amd-presr.ps1'],
}
INSTALLER_FAST221 = {
    **INSTALLER_FAST22,
    'kurulum/Kur.ps1': '8990559cb5129febf9c66afa20f123df360ff919b5e96e9cc275cff6a613a90e',
}
CONTROL_API221 = ('LemmyAmdGet221', 'LemmyAmdSet221')
WRAPPER22 = 'OptiScaler/AmdMfg/LemmyAmdMfg.dll'
CORE22 = 'OptiScaler/AmdMfg/LemmyFsr402.dll'
CORE_SHA22 = 'e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6'
MIT22, NOTICE22 = 'Licenses/AMD-MFG-MIT.txt', 'Licenses/AMD-MFG-NOTICE.md'
# versodv/noexcuse-fg@795c5c85e5bbc1c87328dd7a438d011c8e6ba51e:LICENSE, normalized to LF.
MIT_SHA22 = '0d1a07e546f29c10c5febe1ab07a3b690bda7fd5d17fdba411cefe81dcd30595'
ADDITIONS22 = {WRAPPER22, CORE22, MIT22, NOTICE22}
# The two builds should agree on every new component, script and rebuildable CI binary.
CI_FILES22 = sorted(ADDITIONS22 | set(SCRIPTS.values()) | {
    'kurulum/NrCopies.ps1', 'OptiScaler.dll', 'MochizukiNrRuntime.dll', 'OptiScaler.ini', 'OKU.md',
    'x86/dxgi.dll', 'x86/d3d9.dll', 'x86/opengl32.dll', 'x86/OptiScalerDx9Host.exe',
})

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
    if len(z.namelist()) != len({n.casefold() for n in z.namelist()}):
        raise ValueError('duplicate package entry (ignoring case)')
    return {i.filename: i for i in z.infolist() if not i.filename.endswith('/')}


# Identical data files are represented once in the download. Never alias executable
# components, models or user settings. Both install paths expand to the original tree.
COPY_MAP = 'kurulum/nr-copies.txt'
COPY_PATH = re.compile(r'(?:aco|int4(?:-ultra|-performance)?)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:spv|bin)')


def compact(contents):
    seen, rows = {}, []
    for n in sorted(contents):
        if not n.startswith('dlssnr-amd/') or not COPY_PATH.fullmatch(n[11:]):
            continue
        h = sha(contents[n])
        first = seen.setdefault(h, n)
        if first == n:
            continue
        if contents[first] != contents[n]:
            raise ValueError('unequal files share a digest')
        rows.append(f'{h}\t{first[11:]}\t{n[11:]}\n')
        del contents[n]
    contents[COPY_MAP] = ''.join(rows).encode('ascii')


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


def assemble(ci_zip, old_zip, out_zip, runtimes=None):
    with zipfile.ZipFile(old_zip) as old:
        previous = renodx217.version_of(old) if 'OKU.md' in old.namelist() else None
        main_baseline = renodx217.fast22(old)
        models = {}
        for name, want in MODELS.items():
            data = old.read(name)
            if sha(data) != want:
                sys.exit(f'{name}: previous full installer has {sha(data)}, expected {want}')
            models[name] = data
    with zipfile.ZipFile(ci_zip) as ci, zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        names = files(ci)
        clash = [n for n in MODELS if n in names]
        if clash:
            sys.exit(f'CI package already holds {clash}: PACKAGE_RELEASE.ps1 must refuse models')
        candidate = renodx217.version_of(ci)
        if previous == '2.2.1' or candidate == '2.2.2':
            if (previous, candidate) != ('2.2.1', '2.2.2'):
                raise ValueError('2.2.2 assembly requires the 2.2.1 full installer and the 2.2.2 CI build')
            renodx217.ci_pair(ci, '2.2.2', CI_FILES22)
        elif previous == '2.2' or candidate == '2.2.1':
            if (previous, candidate) != ('2.2', '2.2.1'):
                raise ValueError('2.2.1 assembly requires the 2.2 full installer and the 2.2.1 CI build')
            if main_baseline != renodx217.fast221(ci):
                raise ValueError('2.2 and 2.2.1 must both be main or both be archived installers')
            renodx217.ci_pair(ci, '2.2.1', CI_FILES22)
        elif previous == '2.1.17' or candidate == '2.2':
            if (previous, candidate) != ('2.1.17', '2.2'):
                raise ValueError('2.2 assembly requires the 2.1.17 full installer and the 2.2 CI build')
            if not renodx217.fast22(ci):
                raise ValueError('2.2 assembly requires the reviewed Fast 2.2 CI build')
            renodx217.ci_pair(ci, '2.2', CI_FILES22)
        elif candidate == '2.1.17':
            renodx217.ci_pair(ci, '2.1.17')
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
        compact(contents)
        if sha(contents[COPY_MAP]).encode() not in contents['kurulum/NrCopies.ps1']:
            raise ValueError('revalidate the NR file list against the installer before changing the data set')
        check_entry_points(contents)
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


def upgrade_ini_2117(previous, problems):
    # Compare all lines, including comments, with precisely these two changes authorized.
    previous = previous.replace('\r\n', '\n')
    old = '; Experimental pre-SR vertical cuts. Requires explicit opt-in.\nMochizukiContinuity=false\n'
    new = ('; Auto keeps a ready NR network on compatible native DX12 pre-SR transitions. Set false to disable.\n'
           'MochizukiContinuity=auto\n')
    if previous.count(old) != 1 or '[DlssNr] MochizukiContinuity' not in ini_keys(previous):
        problems.append('invalid continuity default in previous installer')
    return previous.replace(old, new, 1)


def upgrade_ini_22(previous, problems):
    previous = previous.replace('\r\n', '\n')
    anchor = 'UIComposition=auto\n\n; XeFG JitteredMV flag\n'
    addition = (
        '; Log suspected empty HUD-less SDR inputs. Samples only, no changes to the image.\n'
        '; true or false - Default (auto) is false\n'
        'HudlessProbe=auto\n\n'
        '; Experimental SDR. Requires UIComposition=true, separate HUD-less and UI textures,\n'
        '; DrawUIOverFG=false and matching UIPremultipliedAlpha. Includes HudlessProbe.\n'
        '; true or false - Default (auto) is false\n'
        'TranslucentHud=auto\n\n'
    )
    if (previous.count(anchor) != 1 or '[XeFG] UIComposition' not in ini_keys(previous)
            or re.search(r'(?im)^\s*(HudlessProbe|TranslucentHud)\s*=', previous)):
        problems.append('invalid XeFG settings in previous installer')
    return previous.replace(anchor, 'UIComposition=auto\n\n' + addition + '; XeFG JitteredMV flag\n', 1)


def x64_pe(body):
    offset = int.from_bytes(body[60:64], 'little')
    return body[:2] == b'MZ' and body[offset:offset+6] == b'PE\0\0\x64\x86'


def provider_exports(body):
    # Read the x64 export directory without executing code from the archive.
    # Symbol strings elsewhere (e.g. debug info) are not callable ABI entries.
    pe = struct.unpack_from('<I', body, 60)[0]
    optional = pe + 24
    if not x64_pe(body) or struct.unpack_from('<H', body, optional)[0] != 0x20b:
        raise ValueError('not PE32+')
    table = optional + struct.unpack_from('<H', body, pe + 20)[0]
    count = struct.unpack_from('<H', body, pe + 6)[0]
    sections = [struct.unpack_from('<III', body, table + 40*i + 12) for i in range(count)]

    def raw(rva, size=1):
        for start, length, offset in sections:
            if start <= rva and rva + size <= start + length:
                pos = offset + rva - start
                if pos + size <= len(body):
                    return pos
        raise ValueError('invalid export address')

    rva, size = struct.unpack_from('<II', body, optional + 112)
    slots, names, functions, symbols, ordinals = struct.unpack_from('<IIIII', body, raw(rva, 40) + 20)
    if not 0 < names <= slots <= 65536:
        raise ValueError('invalid export count')
    funcs, table, indexes = raw(functions, 4*slots), raw(symbols, 4*names), raw(ordinals, 2*names)
    exported = set()
    for i in range(names):
        start = raw(struct.unpack_from('<I', body, table + i*4)[0])
        name = body[start:body.index(b'\0', start, start+512)].decode('ascii')
        index = struct.unpack_from('<H', body, indexes + i*2)[0]
        if index >= slots or name in exported:
            raise ValueError('invalid export ordinal or duplicate name')
        address = struct.unpack_from('<I', body, funcs + index*4)[0]
        if rva <= address < rva + size:
            raise ValueError('forwarded export')
        raw(address)
        exported.add(name)
    return exported


def check_amd22(new, problems, version, current22):
    if not ADDITIONS22.issubset(new.namelist()):
        problems.append('missing AMD MFG files')
        return
    if sha(new.read(CORE22)) != CORE_SHA22:
        problems.append('wrong AMD MFG core SHA-256')
    wrapper = new.read(WRAPPER22)
    if not x64_pe(wrapper):
        problems.append(f'not an x64 PE: {WRAPPER22}')
    required = ('LemmyAmdReady22', 'LemmyAmdMultiplier22', 'ffxCreateContext', 'ffxDestroyContext',
                'ffxConfigure', 'ffxQuery', 'ffxDispatch')
    if current22 or version in ('2.2.1', '2.2.2'):
        required += CONTROL_API221
    if current22 or version == '2.2.2':
        required += CONTROL_API222
    try:
        exports = provider_exports(wrapper)
    except (ValueError, struct.error) as error:
        problems.append(f'invalid AMD MFG export table: {error}')
        exports = set()
    for api in required:
        if api not in exports:
            problems.append(f'missing AMD MFG API: {api}')
    if sha(new.read(MIT22).replace(b'\r\n', b'\n')) != MIT_SHA22:
        problems.append('wrong AMD MFG MIT license')
    notice = (NOTICE_SHA_FAST221 if current22 and version == '2.2.1' else NOTICE_SHA_FAST22 if current22
              else {'2.2': NOTICE_SHA22, '2.2.1': NOTICE_SHA221, '2.2.2': NOTICE_SHA222}[version])
    if sha(new.read(NOTICE22).replace(b'\r\n', b'\n')) != notice:
        problems.append('AMD MFG notice differs from reviewed source')


def check_build(new, changed, problems, previous, version, current22):
    # The Windows build checks the actual exports with dumpbin. Also reject stale or unpaired
    # DLLs in the assembled ZIP, even when the inner SHA256SUMS was regenerated.
    markers = {
        'OptiScaler.dll': (b'Automatic NR continuity protection', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
        'MochizukiNrRuntime.dll': (b'LEMMY_217_ADAPTIVE_VRAM',),
    }
    with_controls = current22 or version in ('2.2.1', '2.2.2')
    if version == '2.2' or with_controls:
        markers['OptiScaler.dll'] += (b'LemmyAmdReady22',)
        markers['MochizukiNrRuntime.dll'] += (b'LemmyHistory22',)
        check_amd22(new, problems, version, current22)
    allowed = set(SCRIPTS.values()) | set(markers) | {
        'x86/dxgi.dll', 'x86/d3d9.dll', 'x86/opengl32.dll', 'x86/OptiScalerDx9Host.exe',
        'OptiScaler.ini', 'SHA256SUMS.txt', 'OKU.md',
    }
    if with_controls:
        allowed.update((WRAPPER22, NOTICE22))
        markers['OptiScaler.dll'] += (b'LemmyAmdMultiplier22', *(s.encode() for s in CONTROL_API221))
        if not current22 and WRAPPER22 not in changed:
            problems.append(f'stale {previous} binary: {WRAPPER22}')
    if current22 or version == '2.2.2':
        markers['OptiScaler.dll'] += tuple(s.encode() for s in CONTROL_API222)
    shader_changes = renodx217.required_changes(version, current22)
    allowed.update(shader_changes)
    if _os.environ.get('LEMMYLEVNI_RUNTIMES') == '1':
        allowed.update(['OpenFgRuntime.dll', 'OpenSrRuntime.dll'])
    for name in sorted(set(changed) - allowed):
        problems.append(f'unexpected {version} change: {name}')
    renodx217.check_full(new, problems, version, () if version == '2.1.17' else CI_FILES22)
    for name in sorted(shader_changes):
        if name not in changed:
            problems.append(f'stale or missing {version} shader: {name}')
    for name, required in markers.items():
        if name not in changed and not (version == '2.2.1' and name == 'MochizukiNrRuntime.dll'):
            problems.append(f'stale {previous} binary: {name}')
        body = new.read(name)
        if not x64_pe(body):
            problems.append(f'not an x64 PE: {name}')
        if any(key not in body for key in required):
            problems.append(f'missing {version} build marker in {name}')
        for symbol in (b'GetApi', b'DestroyAtExit', b'CanKeep', b'HoldPresentGrid', b'RetireOnQueue', b'GetFrameOrigin'):
            if b'MochizukiNr' + symbol not in body:
                problems.append(f'missing paired API in {name}: MochizukiNr{symbol.decode()}')
    if renodx217.version_of(new) != version:
        problems.append(f'wrong {version} installer guide')


def compare(old_zip, new_zip, old_ver, new_ver, report, upstream_ini=None):
    problems, lines = [], []
    with zipfile.ZipFile(old_zip) as old, zipfile.ZipFile(new_zip) as new:
        a, b = files(old), files(new)
        upgrade22 = (old_ver, new_ver) == UPGRADE22
        # Select the main 2.2.1 policy by the pinned *baseline*, even if the
        # candidate guide was tampered with or belongs to the archived product.
        main221 = (old_ver, new_ver) == UPGRADE221 and renodx217.fast22(old)
        if (old_ver, new_ver) == UPGRADE221 and main221 != renodx217.fast221(new):
            problems.append('wrong 2.2.1 installer guide')
        current22 = main221 or (upgrade22 and renodx217.fast22(new))
        upgrade222 = (old_ver, new_ver) == UPGRADE222
        with_controls = upgrade222 or (old_ver, new_ver) == UPGRADE221
        short_old, short_new = old_ver.split('-')[0], new_ver.split('-')[0]
        if upgrade22 or with_controls:
            if renodx217.version_of(old) != short_old:
                problems.append(f'wrong {short_old} baseline installer guide')
            if upstream_ini:
                problems.append(f'{short_new} does not allow an upstream INI exception')
        elif old_ver == UPGRADE222[0] or new_ver == UPGRADE222[1] or renodx217.version_of(new) == '2.2.2':
            problems.append('expected 2.2.1-lemmylevni -> 2.2.2-lemmylevni')
        elif old_ver == UPGRADE221[0] or new_ver == UPGRADE221[1] or renodx217.version_of(new) == '2.2.1':
            problems.append('expected 2.2-lemmylevni -> 2.2.1-lemmylevni')
        elif (old_ver == UPGRADE22[0] or new_ver == UPGRADE22[1] or renodx217.version_of(new) == '2.2'
              or ADDITIONS22.intersection(b)):
            problems.append('expected 2.1.17-lemmylevni -> 2.2-lemmylevni')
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
            h, sep, p = row.partition(' *')
            if not sep or p in listed:
                problems.append(f'invalid or duplicate SHA256SUMS.txt entry: {p}')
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
        upgrade_2117 = (old_ver, new_ver) == ('2.1.16-lemmylevni', '2.1.17-lemmylevni')
        shader_changes = renodx217.required_changes(short_new, current22) if upgrade_2117 or current22 or upgrade222 else ()
        for n in changed:
            if n in shader_changes:
                continue  # check_build requires the exact changes and verifies the Windows CI bytes.
            if with_controls and n == WRAPPER22:
                continue  # Only this wrapper is rebuilt from the reviewed AMD provider sources.
            if n.startswith('dlssnr-amd/'):
                problems.append(f'dlssnr-amd changed: {n}')
            elif n in RUNTIME_FILES and _os.environ.get('LEMMYLEVNI_RUNTIMES') == '1':
                pass   # OpenFG / OpenSR: rebuilt by CI from the pinned source commit each run, never byte-identical
            elif FG.search(n):
                problems.append(f'frame generation binary changed: {n}')
            elif n.startswith('OptiScaler/') and not BUILT.match(n):
                problems.append(f'prebuilt dependency changed: {n}')
        for n in removed:
            if n.startswith('dlssnr-amd/') or FG.search(n):
                problems.append(f'removed: {n}')
        upgrade_2110 = (old_ver, new_ver) == ('2.1.9-lemmylevni', '2.1.10-lemmylevni')
        upgrade_2111 = (old_ver, new_ver) == ('2.1.10-lemmylevni', '2.1.11-lemmylevni')
        upgrade_2112 = (old_ver, new_ver) == ('2.1.11-lemmylevni', '2.1.12-lemmylevni')
        upgrade_2113 = (old_ver, new_ver) == ('2.1.12-lemmylevni', '2.1.13-lemmylevni')
        upgrade_2114 = (old_ver, new_ver) == ('2.1.13-lemmylevni', '2.1.14-lemmylevni')
        upgrade_2115 = (old_ver, new_ver) == ('2.1.14-lemmylevni', '2.1.15-lemmylevni')
        upgrade_2116 = (old_ver, new_ver) == ('2.1.15-lemmylevni', '2.1.16-lemmylevni')
        same_files = upgrade_2111 or upgrade_2112 or upgrade_2113 or upgrade_2114 or upgrade_2115 or upgrade_2116 or upgrade_2117 or with_controls
        if upgrade_2117 or upgrade22 or with_controls:
            check_build(new, changed, problems, short_old, short_new, current22)
        if (same_files and (added or removed)) or (upgrade22 and (set(added) != ADDITIONS22 or removed)):
            problems.append(f'installed file list changed: {added=} {removed=}')
        if upgrade_2110:
            for n in added:
                if n.casefold().startswith('dlssnr-amd/') or FG.search(n):
                    problems.append(f'unexpected NR or frame generation file: {n}')
        scripts_changed = []
        reviewed = (INSTALLER_FAST221 if main221 else INSTALLER_FAST22 if current22 else INSTALLER22 if upgrade22 else INSTALLER222 if upgrade222
                    else INSTALLER221 if with_controls else {})
        for n, target in SCRIPTS.items():
            previous = target if target in a else n
            if target in reviewed:
                if sha(new.read(target).replace(b'\r\n', b'\n')) != reviewed[target]:
                    problems.append(f'installer script differs from reviewed source: {target}')
                else:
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
                    if not (upgrade_2110 or same_files or upgrade22) and \
                            n in CHANGED_SCRIPTS:
                        scripts_changed.append(target)
                    else:
                        problems.append(f'installer script differs from the previous full installer: {n}')
        ini_old_text = old.read('OptiScaler.ini').decode('utf-8').replace(old_ver, new_ver)
        ini_new_text = new.read('OptiScaler.ini').decode('utf-8')
        if upgrade_2117:
            ini_old_text = upgrade_ini_2117(ini_old_text, problems)
        if upgrade22 or with_controls:
            if old_ver not in old.read('OptiScaler.ini').decode('utf-8'):
                problems.append(f'wrong {short_old} baseline INI version')
        if upgrade22:
            ini_old_text = upgrade_ini_22(ini_old_text, problems)
        if upgrade_2110 or same_files or upgrade22:
            if ini_old_text.splitlines() != ini_new_text.splitlines() or new_ver not in ini_new_text:
                allowed_ini = ('product version and clean continuity default' if upgrade_2117 else
                               'product version and reviewed HUD settings' if upgrade22 else 'product version')
                problems.append(f'{new_ver} must preserve the complete {old_ver} INI except for the {allowed_ini}')
            if old.read('kurulum/NrCopies.ps1') != new.read('kurulum/NrCopies.ps1'):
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
        expected = 'auto' if upgrade_2117 or upgrade22 or with_controls else 'false'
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
            problems.append('OptiScaler.ini differs from the previous full installer beyond the version')
        dl = [n for n in b if n.startswith('dlssnr-amd/')]
        fg = sorted(n for n in b if FG.search(n) and n not in RUNTIME_FILES and n not in added
                    and not (with_controls and n == WRAPPER22))
        lines += [
            f'- ZIP içinde {packed_count} dosya. {len(new_map)} kopya kurulum sırasında oluşturulur.',
            f'- Dosya: {len(a)} -> {len(b)}; aynı {len(same)}, değişen {len(changed)}, eklenen {len(added)}, çıkan {len(removed)}',
            (f'- `dlssnr-amd/` içindeki {len(dl)} dosyadan yalnızca {len(shader_changes)} hızlı geçiş gölgelendiricisi '
             f'değişmeli ve Windows derlemesiyle eşleşmelidir. Diğer bütün dosyalar {short_old} ile eşleşmelidir.'
             if shader_changes else
             f'- `dlssnr-amd/`: {len(dl)} dosya, öncekiyle birebir aynı: '
             f'{"evet" if not [n for n in changed if n.startswith("dlssnr-amd/")] else "HAYIR"} '
             f'(iki model, {len(reuse)} Frame Reuse shader, ağ/RenoDX shader, ACO kayıtları)'),
            f'- Kare üretimi dosyaları ({len(fg)}) birebir aynı: '
            f'{"evet" if not [n for n in changed if n in fg] else "HAYIR"}: ' + ', '.join(f'`{n}`' for n in fg),
            *([f'- OpenFG / OpenSR runtime: CI sabit kaynak commit\'inden yeniden derledi; bayt olarak '
               f'{"aynı" if not [n for n in changed if n in RUNTIME_FILES] else "farklı (derleme tekrarlanabilir değil)"}']
              if _os.environ.get('LEMMYLEVNI_RUNTIMES') == '1' else []),
            *(['- Temiz kurulumda `MochizukiContinuity=false` yerine `auto` beklenir. Diğer ayarlar aşağıda karşılaştırılır.']
              if upgrade_2117 else []),
            *(['- AMD MFG için iki DLL ve iki lisans dosyası eklenir. FSR 4.0.2 için sabit SHA-256 denetlenir.',
               '- XeFG ayarlarına `HudlessProbe=auto` ve `TranslucentHud=auto` eklenir. İkisi de varsayılan olarak kapalıdır.']
              if upgrade22 else []),
            *(['- Özel AMD MFG DLL dosyası Windows derlemesiyle karşılaştırılır. Dokuz dışa aktarılan işlev ve FSR 4.0.2 özeti denetlenir.',
               '- 2.2 ayarları korunur. Yükselticisiz AMD MFG seçimi yalnızca açık istekle yapılır.']
              if with_controls and not (upgrade222 or main221) else []),
            *(['- AMD MFG için on dışa aktarılan işlev, FSR 4.0.2 özeti ve son Windows derlemesi doğrulanır.',
               f'- {short_old} görüntü ve XeFG zamanlama tercihleri korunur.'] if current22 or upgrade222 else []),
            (f'- `OptiScaler.ini`: OpenNR 0.7.2 ile gelen anahtarlar eklendi ({", ".join(ini_added) or "yok"}), kaldırılanlar '
             f'({", ".join(ini_removed) or "yok"}); başka anahtar değişmedi'
             if upstream_ini else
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
