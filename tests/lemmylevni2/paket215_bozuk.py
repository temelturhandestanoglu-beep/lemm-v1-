#!/usr/bin/env python3
"""2.1.15: each version-specific package check of tools/lemmylevni-tam-paket.py rejects a deliberately broken copy
of the real 2.1.15 full installer (run in CI's tam-paket job, after the real comparison passed).

Copies have one change and a rebuilt SHA256SUMS.txt so that the target check must catch it.
  a file added to the installed list, an executable line of kurulum/Kur.ps1, an OptiScaler.ini line beyond the
  version, and kurulum/NrCopies.ps1. For 2.1.17 also reject wrong clean defaults, stale DLLs,
  missing build markers, stale or tampered fast shaders and unexpected file changes. For 2.2
  only the four reviewed AMD MFG components may be added.
  2.2.1 keeps that file list and must pair the new controls with a nine-export AMD provider.
  The Fast candidate replaces both Interleaved variants and keeps the spatial shader.

  python -X utf8 -B tests/lemmylevni2/paket215_bozuk.py OLD.zip NEW.zip 2.1.14-lemmylevni 2.1.15-lemmylevni
"""
import contextlib
import hashlib
import importlib.util
import io
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
spec = importlib.util.spec_from_file_location('tam', ROOT / 'tools/lemmylevni-tam-paket.py')
tam = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tam)


def mutate(original, dst, change):
    # Values are immutable bytes. Every mutation starts from a clean mapping.
    contents = original.copy()
    change(contents)
    contents.pop('SHA256SUMS.txt', None)
    contents['SHA256SUMS.txt'] = ''.join(f'{hashlib.sha256(contents[n]).hexdigest().upper()} *{n}\n'
                                         for n in sorted(contents)).encode('utf-8')
    # Test copies are local and short-lived. Avoid compressing hundreds of MiB for every mutation.
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_STORED) as out:
        for n in sorted(contents):
            out.writestr(n, contents[n])


def main(old, new, old_ver, new_ver):
    def add(c):
        c['Licenses/eklenen-215.txt'] = b'2.1.15 test\n'

    def script(c):
        c['kurulum/Kur.ps1'] = c['kurulum/Kur.ps1'].replace(b"Yaz 'Lemmylevni", b"Yaz  'Lemmylevni", 1)

    def ini(c):
        c['OptiScaler.ini'] = c['OptiScaler.ini'] + b'\r\n; 2.1.15 test\r\n'

    def copies(c):
        c['kurulum/NrCopies.ps1'] = c['kurulum/NrCopies.ps1'] + b'\r\n# 2.1.15 test\r\n'

    upgrade22 = (old_ver, new_ver) == ('2.1.17-lemmylevni', '2.2-lemmylevni')
    upgrade221 = (old_ver, new_ver) == ('2.2-lemmylevni', '2.2.1-lemmylevni')
    with zipfile.ZipFile(old) as baseline:
        main221 = upgrade221 and tam.renodx217.fast22(baseline)
    with_counters = main221 or upgrade22 or (old_ver, new_ver) == tam.UPGRADE222
    amd = upgrade221 or with_counters
    version = new_ver.split('-')[0]
    kur_error = ('installer script differs from reviewed source: kurulum/Kur.ps1' if amd else
                 'installer script differs from the previous full installer: Kur.ps1')
    cases = [('a file added to the installed list', add, 'installed file list changed'),
             ('an executable line of Kur.ps1', script, kur_error),
             ('an OptiScaler.ini line beyond the version', ini, f'{new_ver} must preserve the complete {old_ver} INI'),
             ('kurulum/NrCopies.ps1', copies, 'installer script changed: NrCopies.ps1')]
    if amd or (old_ver, new_ver) == ('2.1.16-lemmylevni', '2.1.17-lemmylevni'):
        def replace(path, old_bytes, new_bytes):
            def change(c):
                assert old_bytes in c[path], path
                c[path] = c[path].replace(old_bytes, new_bytes)
            return change

        def restore(path):
            def change(c):
                with zipfile.ZipFile(old) as z:
                    c[path] = z.read(path)
            return change

        key = b'MochizukiContinuity=auto'
        for value in (b'false', b'true', b'auto\r\nMochizukiContinuity=false'):
            cases.append((f'wrong clean default {value}', replace('OptiScaler.ini', key, b'MochizukiContinuity=' + value),
                          'continuity must be auto'))
        markers = [('OptiScaler.dll', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
                   ('MochizukiNrRuntime.dll', b'LEMMY_217_ADAPTIVE_VRAM')]
        for dll, _ in markers:
            if upgrade221 and dll == 'MochizukiNrRuntime.dll':
                continue  # The 2.2 runtime is compatible and may be byte-identical.
            cases.append((f'old {dll}', restore(dll), f'stale {old_ver.split("-")[0]} binary: {dll}'))
        if amd:
            markers.extend([('OptiScaler.dll', b'LemmyAmdReady22'),
                            ('MochizukiNrRuntime.dll', b'LemmyHistory22')])
            markers.extend(('OptiScaler.dll', symbol) for symbol in
                           (b'LemmyAmdMultiplier22', b'LemmyAmdGet221', b'LemmyAmdSet221'))
        if with_counters:
            markers.append(('OptiScaler.dll', b'LemmyAmdRead222'))
        for dll, marker in markers:
            cases.append((f'no {marker!r} marker in {dll}', replace(dll, marker, bytes(len(marker))),
                          f'missing {version} build marker in {dll}'))

        def flip(path):
            def change(c):
                body = c[path]
                c[path] = body[:-1] + bytes([body[-1] ^ 1])
            return change

        for shader in tam.renodx217.PAIR:
            if amd:
                cases.append((f'missing {shader}', lambda c, p=shader: c.pop(p), f'removed: {shader}'))
                wrong_ci = f'{version} shader differs from CI build: {shader}'
                if with_counters and shader in tam.renodx217.INTERLEAVED:
                    cases.append((f'old {shader}', restore(shader), f'stale or missing {version} shader: {shader}', wrong_ci))
                    cases.append((f'modified {shader}', flip(shader), wrong_ci))
                else:
                    cases.append((f'modified {shader}', flip(shader), f'dlssnr-amd changed: {shader}', wrong_ci))
            else:
                cases.append((f'old {shader}', restore(shader), f'stale or missing 2.1.17 shader: {shader}'))
                cases.append((f'modified {shader}', flip(shader), f'{version} shader differs from CI build: {shader}'))
        other = 'dlssnr-amd/shaders/renodx/renodx_il0.spv'
        cases.append(('unrelated shader', flip(other), f'dlssnr-amd changed: {other}'))
        cases.append(('changed XeFG pacing', replace('OptiScaler.ini', b'ExtraPacing=auto', b'ExtraPacing=true'),
                      f'{new_ver} must preserve the complete {old_ver} INI'))
        cases.append(('missing runtime API', replace('MochizukiNrRuntime.dll', b'MochizukiNrGetFrameOrigin',
                                                   b'MochizukiNrBadFrameOrigin'),
                      'missing paired API in MochizukiNrRuntime.dll: MochizukiNrGetFrameOrigin'))
        cases.append(('changed license', lambda c: c.update({'Licenses/F5_LICENSE.txt': b'bad'}),
                      f'unexpected {version} change: Licenses/F5_LICENSE.txt'))
        if amd:
            for key in (b'HudlessProbe=auto', b'TranslucentHud=auto'):
                cases.append((f'enabled {key!r}', replace('OptiScaler.ini', key, key.replace(b'auto', b'true')),
                              f'{new_ver} must preserve the complete {old_ver} INI'))
            cases.append(('previous INI', restore('OptiScaler.ini'),
                          f'{new_ver} must preserve the complete {old_ver} INI'))
            cases.append(('wrong guide', restore('OKU.md'), f'wrong {version} installer guide'))
            uninstall = 'kurulum/uninstall-amd-presr.ps1'
            if main221:
                cases.append(('same version, unreviewed guide', flip('OKU.md'), 'wrong 2.2.1 installer guide'))
            if upgrade22:
                cases.append(('old uninstaller', restore(uninstall), f'installer script differs from reviewed source: {uninstall}'))
                cases.append(('same version, unreviewed guide', flip('OKU.md'), 'wrong 2.2 installer guide'))
            cases.append(('old installer', restore('kurulum/Kur.ps1'), kur_error))
            worker = 'kurulum/install-amd-presr.ps1'
            worker_change = flip(worker) if with_counters else restore(worker)
            cases.append(('invalid installation worker', worker_change,
                          f'installer script differs from reviewed source: {worker}',
                          f'{version} file differs from CI build: {worker}'))
            for path in ('kurulum/Kur.ps1', uninstall, 'OptiScaler.dll', 'MochizukiNrRuntime.dll', 'x86/dxgi.dll'):
                cases.append((f'modified {path}', flip(path), f'{version} file differs from CI build: {path}'))
            core = 'OptiScaler/AmdMfg/LemmyFsr402.dll'
            wrapper = 'OptiScaler/AmdMfg/LemmyAmdMfg.dll'
            checks = {wrapper: (), core: ('wrong AMD MFG core SHA-256',),
                      'Licenses/AMD-MFG-MIT.txt': ('wrong AMD MFG MIT license',),
                      'Licenses/AMD-MFG-NOTICE.md': ('AMD MFG notice differs from reviewed source',)}
            for path, required in checks.items():
                cases.append((f'missing {path}', lambda c, p=path: c.pop(p), 'installed file list changed'))
                cases.append((f'modified {path}', flip(path), f'{version} file differs from CI build: {path}', *required))
            cases.append(('wrong AMD MFG ABI', replace(wrapper, b'LemmyAmdReady22', b'LemmyAmdReady21'),
                          'missing AMD MFG API: LemmyAmdReady22'))
            cases.append(('missing AMD batch export', replace(wrapper, b'LemmyAmdMultiplier22', b'LemmyAmdMultiplier21'),
                          'missing AMD MFG API: LemmyAmdMultiplier22'))
            cases.append(('extra provider', lambda c: c.update({'OptiScaler/AmdMfg/Other.dll': c[wrapper]}),
                          'installed file list changed'))
            # The main 2.2 already ships the identical ten-export provider ABI.
            # Require CI bytes above and all ten real exports below, including hidden-symbol mutations.
            if not (upgrade22 or main221):
                missing = tam.CONTROL_API222 if with_counters else tam.CONTROL_API221
                cases.append(('old provider', restore(wrapper), f'stale {old_ver.split("-")[0]} binary: {wrapper}',
                              *(f'missing AMD MFG API: {s}' for s in missing)))
            # Keep the symbol in the file but remove its export. A substring scan would pass.
            def hide_export(symbol):
                def change(c):
                    replace(wrapper, symbol, bytes(len(symbol)))(c)
                    c[wrapper] += symbol + b'\0'
                return change

            for api in (tam.CONTROL_API222 if with_counters else ()) + ('LemmyAmdGet221', 'LemmyAmdSet221', 'ffxCreateContext', 'ffxDestroyContext',
                        'ffxQuery', 'ffxConfigure', 'ffxDispatch'):
                cases.append((f'missing {api} export', hide_export(api.encode()), f'missing AMD MFG API: {api}'))
            cases.append(('changed stock core', flip('OptiScaler/amd_fidelityfx_framegeneration_dx12.dll'),
                          'frame generation binary changed: OptiScaler/amd_fidelityfx_framegeneration_dx12.dll'))
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        # Inflate the full candidate once for all cases. The verified baseline
        # and the external CI reference are still opened by the real comparator.
        with zipfile.ZipFile(new) as z:
            original = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
        for name, change, *expected in cases:
            dst = Path(tmp) / 'bozuk.zip'
            mutate(original, dst, change)
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                code = tam.compare(old, str(dst), old_ver, new_ver, str(Path(tmp) / 'rapor.md'))
            if code and all(reason in text.getvalue() for reason in expected):
                print(f'PASS rejected {name}: {", ".join(expected)}')
            else:
                failed += 1
                print(f'FAIL not rejected as expected: {name} (exit {code})')
                print(text.getvalue()[-2000:])
    if failed:
        return 1
    print(f'PASS paket215_bozuk: the {old_ver} -> {new_ver} checks reject each of {len(cases)} deliberately broken packages')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
