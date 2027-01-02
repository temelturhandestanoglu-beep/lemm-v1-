"""Compare the real installer against its published predecessor, after intentional corruption.
Regenerate SHA256SUMS.txt after each mutation to test the independent validation rules.

  python -X utf8 -B tests/lemmylevni2/paket215_bozuk.py OLD.zip NEW.zip 2.1.20-lemmylevni 2.1.23-lemmylevni
"""
import contextlib
import hashlib
import importlib.util
import io
import os
from unittest.mock import patch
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
        c['kurulum/nr-retired.txt'] = c['kurulum/nr-retired.txt'] + b'\r\n# 2.1.15 test\r\n'

    candidate = (old_ver, new_ver) == ('2.1.20-lemmylevni', '2.1.23-lemmylevni')
    script_error = ('installer script differs from reviewed source: Kur.ps1' if candidate else
                    'installer script differs from the previous full installer: Kur.ps1')
    cases = [('a file added to the installed list', add, 'installed file list changed'),
             ('an executable line of Kur.ps1', script, script_error),
             ('an OptiScaler.ini line beyond the version', ini, f'{new_ver} must preserve the complete {old_ver} INI'),
             ('kurulum/nr-retired.txt', copies, 'installer retirement list changed')]
    if candidate:
        cases.append(('recovery script changed', lambda c: c.update({'kurulum/Recovery.ps1': b'# wrong'}), 'installer recovery script differs'))
        previous, current = old_ver.split('-')[0], new_ver.split('-')[0]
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

        ini_error = f'{new_ver} must preserve the complete {old_ver} INI'
        for label, needle, changed in (
                ('obsolete hotfix key', b'ResizeReleasedSwapchain=auto', b'ResizeReleasedSwapchain=auto\r\nManualInputPolling=auto'),
                ('incorrect layer note', b'The optimized model fixes the layer layout.', b'Different layer setting.'),
                ('changed layer value', b'MochizukiOptimizedLayers=3', b'MochizukiOptimizedLayers=2')):
            cases.append((label, replace('OptiScaler.ini', needle, changed), ini_error))
        cases.append(('branch README in package', replace('Licenses/OpenNR_README.md', b'# OpenNR OptiScaler',
                      b'# OpenNR OptiScaler\n[branch](evidence/2.1.23/README.md)'),
                      f'unexpected {current} change: Licenses/OpenNR_README.md'))
        key = b'MochizukiContinuity=auto'
        for value in (b'false', b'true', b'auto\r\nMochizukiContinuity=false'):
            cases.append((f'wrong clean default {value}', replace('OptiScaler.ini', key, b'MochizukiContinuity=' + value),
                          'continuity must be auto'))
        for dll, marker in (('OptiScaler.dll', 'LEMMY_GUARD_WARMUP'.encode('utf-16le')),
                            ('MochizukiNrRuntime.dll', b'LEMMY_217_ADAPTIVE_VRAM')):
            cases.append((f'old {dll}', restore(dll), f'stale {previous} binary: {dll}'))
            cases.append((f'no {current} marker in {dll}', replace(dll, marker, bytes(len(marker))),
                          f'missing {current} build marker in {dll}'))

        hotfix = b'Mochizuki v0.1.2-alpha-hotfix abefa733'
        cases.append(('pre-hotfix NR runtime', replace('MochizukiNrRuntime.dll', hotfix, bytes(len(hotfix))),
                      f'missing {current} build marker in MochizukiNrRuntime.dll'))

        def flip_last_bit(path):
            def change(c):
                body = c[path]
                c[path] = body[:-1] + bytes([body[-1] ^ 1])
            return change

        for kind in ('.spv', '.nrp', '.delta'):
            asset = next(n for n in tam.rdna4_219.FILES if n.endswith(kind))
            cases.append((f'modified {asset}', flip_last_bit(asset), 'RDNA 4 SHA-256 mismatch: ' + asset))
            cases.append((f'missing {asset}', lambda c, path=asset: c.pop(path), 'RDNA 4 inventory mismatch'))
        for entry in ('dlssnr-amd/aco-cache/r4-small.nrb', 'dlssnr-amd/partial.nrb.tmp'):
            cases.append(('local weights', lambda c, path=entry: c.update({path: b'local'}), 'forbidden: ' + entry))
        for shader in (*tam.renodx217.PAIR, *tam.renodx217.CHANGED, *tam.renodx217.ADDED):
            cases.append((f'modified {shader}', flip_last_bit(shader), f'{current} shader differs from CI build: {shader}'))
        for name, path in tam.SCRIPTS.items():
            if name != 'Kur.ps1':
                cases.append((f'modified {path}', flip_last_bit(path), f'installer script differs from reviewed source: {name}'))
        for shader in (*tam.renodx217.PAIR, *tam.renodx217.CHANGED, *tam.renodx217.ADDED):
            cases.append((f'missing {shader}', lambda c, path=shader: c.pop(path), 'installed file list changed'))
        cases.append(('retired Sade V1', lambda c: c.update({'dlssnr-amd/shaders/renodx/renodx_il_sade1.spv': b'old'}),
                      'installed file list changed'))
        for name in ('OpenFgRuntime.dll','OpenSrRuntime.dll','opensr/rrl_blk32_1_f8txf.spv','openfg/blend_lite.spv'):
            cases.append((f'old runtime file {name}', restore(name), f'differs from open-runtimes: {name}'))
        cases.append(('old lighting leftover', lambda c: c.update({sorted(tam.RETIRED)[0]: b'stale'}), 'installed file list changed'))
        cases.append(('altered OpenFG', flip_last_bit('OpenFgRuntime.dll'), 'differs from open-runtimes: OpenFgRuntime.dll'))
        cases.append(('obsolete title', replace('OKU.md', b'# Lemmylevni 2.1.23', b'# Lemmylevni 2.1.20'),
                      f'wrong {current} installer guide'))
        other = 'dlssnr-amd/shaders/renodx/renodx_il0.spv'
        cases.append(('unrelated shader', flip_last_bit(other), f'dlssnr-amd changed: {other}'))
        cases.append(('changed XeFG pacing', replace('OptiScaler.ini', b'ExtraPacing=auto', b'ExtraPacing=true'),
                      f'{new_ver} must preserve the complete {old_ver} INI'))
        cases.append(('missing runtime API', replace('MochizukiNrRuntime.dll', b'MochizukiNrGetFrameOrigin',
                                                   b'MochizukiNrBadFrameOrigin'),
                      'missing paired API in MochizukiNrRuntime.dll: MochizukiNrGetFrameOrigin'))
        for dll in ('MochizukiNrRuntime.dll', 'OptiScaler.dll'):
            cases.append((f'missing 2.1.23 grid API in {dll}', replace(dll, b'MochizukiNrHoldGridTyped',
                                                                      b'MochizukiNrHoldGridBogus'),
                          f'missing paired API in {dll}: MochizukiNrHoldGridTyped'))
            cases.append((f'missing frame-aware handoff in {dll}', replace(dll, b'MochizukiNrHoldGridFrame',
                                                                           b'MochizukiNrHoldGridBogus'),
                          f'missing paired API in {dll}: MochizukiNrHoldGridFrame'))
        cases.append(('changed license', lambda c: c.update({'Licenses/F5_LICENSE.txt': b'bad'}),
                      f'unexpected {current} change: Licenses/F5_LICENSE.txt'))
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        if candidate:
            # All three checks see re-sealed files. A failed CRC or stale manifest would not test the shader gates.
            shader = next(iter(tam.renodx217.CHANGED))
            broken = Path(tmp) / 'broken.zip'
            mutate(os.environ['LEMMY_217_CI_ZIP'], broken, flip_last_bit(shader))
            try:
                tam.assemble(broken, old, Path(tmp) / 'must-not-install.zip', os.environ['LEMMY_218_RUNTIMES'])
            except ValueError as error:
                if str(error) != f'unapproved CI shader: {shader}':
                    raise
                print('PASS assemble rejected a re-sealed CI ZIP with one bit of a shader changed')
            else:
                raise AssertionError('assemble accepted a changed shader')
            spec = importlib.util.spec_from_file_location('audit', ROOT / 'tools/zip-denetim.py')
            audit = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(audit)
            mutate(new, broken, flip_last_bit(shader))
            for linked in (True, False):
                # With no environment variable, the ZIP itself must still trigger validation.
                with patch.dict(os.environ):
                    if not linked:
                        os.environ.pop('LEMMY_217_CI_ZIP', None)
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        code = audit.main(['zip-denetim.py', str(broken), str(old)])
                    expected = f'shader differs from CI build: {shader}' if linked else 'LEMMY_217_CI_ZIP must point'
                    if code != 1 or expected not in output.getvalue():
                        raise AssertionError(f'ZIP shader gate missed ({linked=}): {output.getvalue()}')
                    print(f'PASS zip-denetim rejected a re-sealed full ZIP ({linked=}): {expected}')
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
