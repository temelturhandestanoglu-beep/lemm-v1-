#!/usr/bin/env python3
"""2.1.15: each version-specific package check of tools/lemmylevni-tam-paket.py rejects a deliberately broken copy
of the real 2.1.15 full installer (run in CI's tam-paket job, after the real comparison passed).

Four copies, each with one change and a rebuilt SHA256SUMS.txt so that only the targeted check can object:
  a file added to the installed list, an executable line of kurulum/Kur.ps1, an OptiScaler.ini line beyond the
  version, and kurulum/NrCopies.ps1.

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
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as out:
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
    print(f'PASS paket215_bozuk: the {old_ver} -> {new_ver} checks reject each of 4 deliberately broken packages')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
