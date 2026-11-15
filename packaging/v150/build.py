#!/usr/bin/env python3
"""Lemmylevni 1.5 package from the 1.4.9 package tree.

  build.py --base <Lemmylevni-1.4.9 dir> --out <dir> --optiscaler <OptiScaler.dll> --readme <1.5-OKU.md> --repo <repo>

What changes against 1.4.9 (everything else is carried over byte for byte and re-listed):
  - opennr/OptiScaler.dll: the 1.5 build (hash, size and export digest in the manifests follow the file)
  - removed, as approved on 13 Nov 2026: Gelistirme/, Kanitlar/ (historical records the installer never installs)
  - the per-version notes of 1.3.5 .. 1.4.9 go into Gecmis-Surum-Notlari.md, newest first; the files go
  - labels 1.4.9 -> 1.5
Kept on purpose: Teshis/ (NR-TEKRAR.exe is a recorded tool), kaynak-yamalari/ (recorded source patches),
TEST-SONUCLARI.json, NR-GORSEL-KABUL.md (referenced), Licenses/.
The integrity lists are regenerated from the files; a listed file that no longer exists drops its row only if it is
one of the removed ones (anything else missing is an error).
"""
import argparse, hashlib, importlib.util, pathlib, shutil, sys

ap = argparse.ArgumentParser()
for name in ('base', 'out', 'optiscaler', 'readme', 'repo'):
    ap.add_argument('--' + name, required=True)
a = ap.parse_args()
src, repo = pathlib.Path(a.base), pathlib.Path(a.repo)
dst = pathlib.Path(a.out) / 'Lemmylevni-1.5'
spec = importlib.util.spec_from_file_location('fin', repo / 'packaging/v11/finalize.py')
fin = importlib.util.module_from_spec(spec); spec.loader.exec_module(fin)
if dst.parent.exists():
    shutil.rmtree(dst.parent)
shutil.copytree(src, dst)
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
BOM = b'\xef\xbb\xbf'
MANIFESTS = ['installer/components.json', 'installer/h024/payload.json', 'BUILD-INFO.json']


def sub(rel, pairs, must=True):
    p = dst / rel; b = p.read_bytes(); bom = b.startswith(BOM); t = b.decode('utf-8-sig')
    for old, new in pairs:
        if must:
            assert old in t, (rel, old)
        t = t.replace(old, new)
    p.write_bytes((BOM if bom else b'') + t.encode('utf-8'))


# 1. the binary, with every reference to its hash, size and exports
p = dst / 'opennr/OptiScaler.dll'
old = (sha(p), p.stat().st_size, fin.pe_exports_digest(p))
shutil.copyfile(a.optiscaler, p)
new = (sha(p), p.stat().st_size, fin.pe_exports_digest(p))
for rel in MANIFESTS:
    q = dst / rel; t = q.read_bytes(); refs = t.count(old[0].encode())
    t = t.replace(old[0].encode(), new[0].encode()).replace(b'"bytes": %d' % old[1], b'"bytes": %d' % new[1])
    t = t.replace(old[2].encode(), new[2].encode())
    q.write_bytes(t); print('OptiScaler.dll', rel, 'refs', refs, 'exports changed', old[2] != new[2])

# 2. removals
removed = []
for folder in ('Gelistirme', 'Kanitlar'):
    removed += [str(f.relative_to(dst)).replace('\\', '/') for f in (dst / folder).rglob('*') if f.is_file()]
    shutil.rmtree(dst / folder)

# 3. one history file
notes = ['1.4.9-OKU.md', 'Gecmis-1.4.8-OKU.md', 'Gecmis-1.4.7.4-OKU.md', '1.4.6-OKU.md', '1.4.5-OKU.md', '1.4.1-OKU.md',
         '1.3.6-OKU.md', '1.3.5-OKU.md']
history = dst / 'Gecmis-Surum-Notlari.md'
merged = '# Lemmylevni: önceki sürümlerin notları (yeniden eskiye)\n\nGüncel sürüm: 1.5-OKU.md.\n'
for n in notes:
    merged += '\n\n---\n\n<!-- ' + n + ' -->\n' + (dst / n).read_text(encoding='utf-8-sig').strip() + '\n'
    (dst / n).unlink(); removed.append(n)
merged += '\n\n---\n\n' + history.read_text(encoding='utf-8-sig').strip() + '\n'
history.write_text(merged, encoding='utf-8')
shutil.copyfile(a.readme, dst / '1.5-OKU.md')

# 4. labels and pointers
for rel in ['installer/tr-TR.json', 'installer/runtime-files.txt', 'installer/h024/diagnostics.ps1',
            'installer/components.json', 'installer/h024/payload.json', 'BUILD-INFO.json', 'OKU-BENI.md', 'KULLANIM.md']:
    sub(rel, [('1.4.9', '1.5')])
sub('KULLANIM.md', [('1.4.6-OKU.md', 'Gecmis-Surum-Notlari.md')], must=False)
sub('OKU-BENI.md', [('Kanitlar/Tarihsel-1.4.5 ve Kanitlar/Tarihsel-FG1 önceki sonuçları',
                     'Önceki sürümlerin kanıt klasörleri 1.5 paketinde yok (kaynak zip\'inde ve depoda duruyor); önceki sonuçları')],
    must=False)


# 5. integrity lists from the files
def relist(rel, hcol, pcol, ncols):
    p = dst / rel; out = []; changed = []; dropped = []
    for line in p.read_bytes().split(b'\n'):
        row = line.rstrip(b'\r').split(b'\t')
        if len(row) == ncols and len(row[hcol].lstrip(BOM)) == 64:
            name = row[pcol].decode(); f = dst / name
            if not f.exists():
                assert name in removed, 'listed file missing: ' + name
                dropped.append(name); continue
            h = sha(f).encode()
            if h != row[hcol].lstrip(BOM):
                changed.append(name); line = line.replace(row[hcol].lstrip(BOM), h)
        out.append(line)
    data = b'\n'.join(out)
    if dropped and not data.startswith(BOM) and p.read_bytes().startswith(BOM):
        data = BOM + data
    p.write_bytes(data); print(rel, 'changed', len(changed), 'dropped', len(dropped))


relist('installer/runtime-files.txt', 1, 2, 3)
relist('installer/critical-files.txt', 0, 1, 2)
relist('installer/critical-files.txt', 0, 1, 2)
left = [f for f in removed if (dst / f).exists()]
assert not left, left
print('files', sum(1 for f in dst.rglob('*') if f.is_file()), 'removed', len(removed))
