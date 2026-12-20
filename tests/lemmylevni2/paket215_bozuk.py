#!/usr/bin/env python3
"""2.1.15: each version-specific package check of tools/lemmylevni-tam-paket.py rejects a deliberately broken copy
of the real 2.1.15 full installer (run in CI's tam-paket job, after the real comparison passed).

Copies have one change and a rebuilt SHA256SUMS.txt so that the target check must catch it.
  a file added to the installed list, an executable line of kurulum/Kur.ps1, an OptiScaler.ini line beyond the
  version, and kurulum/NrCopies.ps1. For 2.1.17 also reject wrong clean defaults, stale DLLs,
  missing build markers, stale or tampered fast shaders and unexpected file changes.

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


def mutate(src, dst, change):
    with zipfile.ZipFile(src) as z:
        contents = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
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

    cases = [('a file added to the installed list', add, 'installed file list changed'),
             ('an executable line of Kur.ps1', script, 'installer script differs from the previous full installer: Kur.ps1'),
             ('an OptiScaler.ini line beyond the version', ini, f'{new_ver} must preserve the complete {old_ver} INI'),
             ('kurulum/NrCopies.ps1', copies, 'installer script changed: NrCopies.ps1')]
    if (old_ver, new_ver) == ('2.1.16-lemmylevni', '2.1.17-lemmylevni'):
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
        for dll, marker in (('OptiScaler.dll', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
                            ('MochizukiNrRuntime.dll', b'LEMMY_217_ADAPTIVE_VRAM')):
            cases.append((f'old {dll}', restore(dll), f'stale 2.1.16 binary: {dll}'))
            cases.append((f'no 2.1.17 marker in {dll}', replace(dll, marker, bytes(len(marker))),
                          f'missing 2.1.17 build marker in {dll}'))

        def change_shader(path):
            def change(c):
                body = c[path]
                c[path] = body[:-1] + bytes([body[-1] ^ 1])
            return change

        for shader in tam.renodx217.PAIR:
            cases.append((f'old {shader}', restore(shader), f'stale or missing 2.1.17 shader: {shader}'))
            cases.append((f'modified {shader}', change_shader(shader), f'2.1.17 shader differs from CI build: {shader}'))
        other = 'dlssnr-amd/shaders/renodx/renodx_il0.spv'
        cases.append(('unrelated shader', change_shader(other), f'dlssnr-amd changed: {other}'))
        cases.append(('changed XeFG pacing', replace('OptiScaler.ini', b'ExtraPacing=auto', b'ExtraPacing=true'),
                      f'{new_ver} must preserve the complete {old_ver} INI'))
        cases.append(('missing runtime API', replace('MochizukiNrRuntime.dll', b'MochizukiNrGetFrameOrigin',
                                                   b'MochizukiNrBadFrameOrigin'),
                      'missing paired API in MochizukiNrRuntime.dll: MochizukiNrGetFrameOrigin'))
        cases.append(('changed license', lambda c: c.update({'Licenses/F5_LICENSE.txt': b'bad'}),
                      'unexpected 2.1.17 change: Licenses/F5_LICENSE.txt'))
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, change, expected in cases:
            dst = Path(tmp) / 'bozuk.zip'
            mutate(new, dst, change)
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                code = tam.compare(old, str(dst), old_ver, new_ver, str(Path(tmp) / 'rapor.md'))
            if code and expected in text.getvalue():
                print(f'PASS rejected {name}: "{expected}"')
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
