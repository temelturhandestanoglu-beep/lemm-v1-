"""Lemmylevni full installer ZIP check.

Every entry's CRC (zipfile.testzip), entry names unique ignoring case, the inner SHA256SUMS.txt verified against
every file, the SHA-256 of the two Mochizuki models and, given the previous full installer, that both models are
byte-identical to its. Prints the entry count, the model hashes and the ZIP's own SHA-256 and size. Exit 1 on any
problem. Lemmylevni's own shaders must match the model-free Windows build in LEMMY_217_CI_ZIP.

  python tools/zip-denetim.py NEW_TAM_ZIP [PREVIOUS_TAM_ZIP]
"""
import hashlib
import os
import sys
import zipfile
import rdna4_219
import renodx217

MODELS = ('dlssnr-amd/dlssnr.bin', 'dlssnr-amd/dlssnr-small.bin')


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    path = argv[1]
    problems = []
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad is not None:
            print(f'FAIL CRC mismatch: {bad}')
            return 1
        names = z.namelist()
        if len(names) != len({n.casefold() for n in names}):
            problems.append('entry names repeat (ignoring case)')
        title = z.read('OKU.md').decode('utf-8-sig').splitlines()[:1] if 'OKU.md' in names else []
        candidate = title == ['# Lemmylevni 2.1.19']
        if not candidate and (os.environ.get('LEMMY_217_CI_ZIP') or renodx217.own(names)):
            problems.append('missing or unrecognized installer version')
        if candidate:
            renodx217.check_full(z, problems)
            try:
                rdna4_219.verify_files(names, z.read)
            except (ValueError, KeyError) as exc:
                problems.append(str(exc))
            for name in (*renodx217.PAIR, *renodx217.CHANGED, *renodx217.ADDED):
                if name in names:
                    print(f'FAST_SHADER {name} SHA256={sha(z.read(name))}')
        listed = {}
        for row in z.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, _, name = row.partition(' *')
            listed[name] = digest.upper()
        files = [n for n in names if not n.endswith('/') and n != 'SHA256SUMS.txt']
        if set(listed) != set(files):
            problems.append('SHA256SUMS.txt and the ZIP list different files')
        wrong = [n for n in files if listed.get(n) != sha(z.read(n))]
        if wrong:
            problems.append(f'SHA256SUMS.txt does not verify {len(wrong)} file(s), first {wrong[0]}')
        models = {}
        for m in MODELS:
            if m not in names:
                problems.append(f'model missing: {m}')
            else:
                models[m] = sha(z.read(m))
                print(f'MODEL {m} SHA256={models[m]}')
        if len(argv) == 3:
            with zipfile.ZipFile(argv[2]) as old:
                for m in MODELS:
                    if m in models and (m not in old.namelist() or sha(old.read(m)) != models[m]):
                        problems.append(f'{m} differs from the previous full installer')
                if candidate:
                    for n in renodx217.PAIR:
                        if n not in old.namelist() or n not in names or old.read(n) != z.read(n):
                            problems.append(f'changed or missing published shader: {n}')
                    for n in renodx217.CHANGED:
                        if n not in old.namelist() or n not in names or old.read(n) == z.read(n):
                            problems.append(f'stale or missing 2.1.19 shader: {n}')
                    for n in renodx217.ADDED:
                        if n in old.namelist() or n not in names:
                            problems.append(f'expected a new shader: {n}')
        print(f'ENTRY_COUNT={len(names)} FILES={len(files)} CRC=ok')
    with open(path, 'rb') as f:
        whole = sha(f.read())
    print(f'ZIP_SHA256={whole} SIZE={os.path.getsize(path)}')
    for p in problems:
        print('FAIL ' + p)
    if not problems:
        print('zip-denetim: CRC, names, SHA256SUMS.txt and models verified')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
