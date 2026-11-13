"""relabel.py <package dir> <readme.md> <core revision> <x86 revision>

Turns the 1.4.6 package tree into the 1.4.7 package: every installer/readme label that the
player sees says 1.4.7, the release record names the real core and x86 bridge revisions, and the
integrity lists (runtime-files.txt, critical-files.txt) are recomputed for every file changed.
Logic constants of the installer (receipt schema 'H023'/'1.1') are not touched."""
import hashlib, json, pathlib, sys

P = pathlib.Path(sys.argv[1]); readme = pathlib.Path(sys.argv[2]).read_text(encoding='utf-8')
core, x86 = sys.argv[3], sys.argv[4]
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()

def edit(rel, pairs, count=None):
    p = P / rel; t = p.read_text(encoding='utf-8-sig'); bom = p.read_bytes().startswith(b'\xef\xbb\xbf')
    for old, new in pairs:
        n = t.count(old)
        assert n >= 1, (rel, old)
        t = t.replace(old, new)
    p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + t.encode('utf-8'))
    print('edited', rel)

edit('installer/tr-TR.json', [('Lemmylevni 1.4.6', 'Lemmylevni 1.4.7')])
edit('installer/h024/diagnostics.ps1', [("version='1.4.6'", "version='1.4.7'")])
edit('installer/runtime-files.txt', [('# Lemmylevni 1.4.6 ', '# Lemmylevni 1.4.7 ')])
release = ('  "release_147": {\n'
           '    "package_version": "1.4.7",\n'
           f'    "core_source_revision": "{core}",\n'
           f'    "x86_bridge_source_revision": "{x86}",\n'
           '    "core_log_identity": "OptiScaler v1.4.7-lemmylevni",\n'
           '    "status": "build and installer tests only; in-game validation pending",\n'
           '    "readme": "1.4.7-OKU.md"\n'
           '  },\n'
           '  "release_146": {')
for rel in ['installer/h024/payload.json', 'BUILD-INFO.json']:
    edit(rel, [('"product": "Lemmylevni 1.4.6"', '"product": "Lemmylevni 1.4.7"'),
               ('"product_version": "1.4.6"', '"product_version": "1.4.7"'),
               ('"version": "1.4.6",\n    "status": "pending"', '"version": "1.4.7",\n    "status": "pending"'),
               ('"details": "TEST-SONUCLARI.json; 1.4.6-OKU.md"', '"details": "TEST-SONUCLARI.json; 1.4.7-OKU.md"'),
               ('  "release_146": {', release)])
    json.loads((P / rel).read_text(encoding='utf-8-sig'))
edit('OKU-BENI.md', [('# Lemmylevni 1.4.6 — birleşik ana paket', '# Lemmylevni 1.4.7 — birleşik ana paket\n\n'
                      '1.4.7 değişiklikleri, tanı satırları ve doğrulama durumu: **1.4.7-OKU.md**.\n'
                      f'Çekirdek kaynağı `{core}`; oyun logunda "OptiScaler v1.4.7-lemmylevni" görülür.\n'
                      'Aşağıdaki 1.4.6 bölümleri tarihsel kayıttır.\n\n## 1.4.6 (tarihsel)')])
edit('installer/components.json', [('"version": "1.4.5-fg1",', '"version": "1.4.7",')])
json.loads((P / 'installer/components.json').read_text(encoding='utf-8-sig'))
edit('KULLANIM.md', [('# Lemmylevni 1.4.6 kullanım kılavuzu', '# Lemmylevni 1.4.7 kullanım kılavuzu')])
old = P / '1.4.7-TEST-OKU.md'
if old.exists(): old.unlink()
(P / '1.4.7-OKU.md').write_text(readme, encoding='utf-8')

# runtime-files.txt: target \t sha \t source  -> refresh sha of changed sources
rt = P / 'installer/runtime-files.txt'; rows = []; changed = []
for line in rt.read_text(encoding='utf-8-sig').split('\n'):
    r = line.rstrip('\r').split('\t')
    if len(r) == 3 and len(r[1]) == 64 and (P / r[2]).is_file():
        h = sha(P / r[2])
        if h != r[1]: changed.append(r[2]); line = line.replace(r[1], h)
    rows.append(line)
bom = rt.read_bytes().startswith(b'\xef\xbb\xbf')
rt.write_bytes((b'\xef\xbb\xbf' if bom else b'') + '\n'.join(rows).encode('utf-8'))
print('runtime-files updated:', changed)

c = P / 'installer/critical-files.txt'; out = []; ch = []; B = b'\xef\xbb\xbf'
for l in c.read_bytes().split(b'\n'):
    r = l.rstrip(b'\r').split(b'\t')
    if len(r) == 2 and len(r[0].lstrip(B)) == 64:
        h = sha(P / r[1].decode()).encode()
        if h != r[0].lstrip(B): ch.append(r[1].decode()); l = l.replace(r[0].lstrip(B), h)
    out.append(l)
c.write_bytes(b'\n'.join(out)); print('critical updated:', ch)
