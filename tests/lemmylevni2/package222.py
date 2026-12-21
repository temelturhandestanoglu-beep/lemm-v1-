"""Check the paired main 2.2.1 distribution and reject old AMD providers."""
from pathlib import Path
from io import BytesIO
import runpy
import sys
import tempfile
import zipfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools'))
tam = runpy.run_path(str(root / 'tools/lemmylevni-tam-paket.py'))
for name in ('2.1.17', '2.2', '2.2.1', '2.2.2', '2.2.20'):
    with zipfile.ZipFile(BytesIO(), 'w') as z:
        z.writestr('OKU.md', f'# Lemmylevni {name}\n')
        assert tam['renodx217'].version_of(z) == (name if name != '2.2.20' else None), name

baseline = '6c376d489119cc4fcf090694b3506a4421a85e29d3de5c5deef1488b2bd8bba9'
assert tam['UPGRADE22'] == ('2.1.17-lemmylevni', '2.2-lemmylevni')
assert tam['UPGRADE221'] == ('2.2-lemmylevni', '2.2.1-lemmylevni')
assert tam['UPGRADE222'] == ('2.2.1-lemmylevni', '2.2.2-lemmylevni')
assert tam['CONTROL_API222'] == ('LemmyAmdRead222',)
flow = (root / '.github/workflows/lemmylevni-2.yml').read_text()
for key in ('ONCEKI_SHA: ' + baseline, 'ONCEKI_ZIP: Lemmylevni-2.2-Tam-Kurulum.zip',
            'YENI_SURUM: 2.2.1-lemmylevni\n', 'ONCEKI_ETIKET: lemmylevni-2.2-ana\n',
            'ONCEKI_SURUM: 2.2-lemmylevni\n', 'AD: Lemmylevni-2.2.1\n',
            '-Version 2.2.1-lemmylevni -Name Lemmylevni-2.2.1\n', 'work/lemmylevni-2.2.1-ana'):
    assert key in flow, key
assert baseline in (root / 'tests/lemmylevni2/installer_test.ps1').read_text()
assert "'LemmyAmdRead222'" in (root / 'lemmylevni/Kur.ps1').read_text(encoding='utf-8-sig')
assert 'title Lemmylevni 2.2.1\n' in (root / 'lemmylevni/KUR.bat').read_text()
resources = (root / 'OptiScaler/resource.h').read_text()
assert 'VER_LEMMYLEVNI_VERSION "2.2.1"' in resources
assert 'VER_FORK_TAG "-opennr+lemmylevni-2.2.1"' in resources
for name, digest in tam['INSTALLER_FAST221'].items():
    script = Path(name).name
    source = root / ('lemmylevni' if script == 'Kur.ps1' else 'tools') / script
    assert tam['sha'](source.read_bytes().replace(b'\r\n', b'\n')) == digest, name
assert tam['sha']((root / 'tools/amd-mfg/NOTICE.md').read_bytes().replace(b'\r\n', b'\n')) == tam['NOTICE_SHA_FAST221']
reno = tam['renodx217']
guide = (root / 'lemmylevni/OKU.md').read_text()
assert guide.startswith('# Lemmylevni 2.2.1\n\n## Hızlı 2 Geçiş düzeltmesi\n')
for body, current in ((guide, True), (guide.replace('\n', '\r\n'), True), (guide + ' ', False), ('# Lemmylevni 2.2.1\n', False)):
    with zipfile.ZipFile(BytesIO(), 'w') as z:
        z.writestr('OKU.md', body)
        assert reno.fast221(z) == current and not reno.fast22(z)
        assert reno.required_changes('2.2.1', reno.main_fast(z)) == (reno.INTERLEAVED if current else ())
assert reno.required_changes('2.2', True) == reno.INTERLEAVED
assert reno.required_changes('2.2.1', False) == ()
assert reno.GUIDE_ORIGINAL221 != reno.GUIDE_FAST221
print('PASS main 2.2.1 full installer, pinned main 2.2 upgrade, Fast shaders and AMD counters')

# Exercise construction and actual invocation of the first negative case without
# the model archive, before spending a full Windows run on the installer suite.
broken = runpy.run_path(str(Path(__file__).with_name('paket215_bozuk.py')))

class FirstCaseVerified(Exception):
    pass

def first_case(old, path, old_ver, new_ver, report):
    with zipfile.ZipFile(path) as bad:
        assert bad.read('Licenses/eklenen-215.txt') == b'2.1.15 test\n'
        assert b' *Licenses/eklenen-215.txt' in bad.read('SHA256SUMS.txt')
    raise FirstCaseVerified

broken['tam'].compare = first_case
with tempfile.TemporaryDirectory() as tmp:
    sample = Path(tmp) / 'seed.zip'
    with zipfile.ZipFile(sample, 'w') as z:
        z.writestr('OKU.md', 'test')
    for previous, current in (tam['UPGRADE22'], tam['UPGRADE221'], tam['UPGRADE222']):
        try:
            broken['main'](sample, sample, previous, current)
        except FirstCaseVerified:
            continue
        raise AssertionError('No negative case executed')
print('PASS smoke test for the negative package suite, 2.2 through 2.2.2')
