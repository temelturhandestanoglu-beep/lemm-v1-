"""Check the paired 2.2.2 distribution and reject old AMD providers."""
from pathlib import Path
from io import BytesIO
import runpy
import sys
import zipfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools'))
tam = runpy.run_path(str(root / 'tools/lemmylevni-tam-paket.py'))
for name in ('2.1.17', '2.2', '2.2.1', '2.2.2', '2.2.20'):
    with zipfile.ZipFile(BytesIO(), 'w') as z:
        z.writestr('OKU.md', f'# Lemmylevni {name}\n')
        assert tam['renodx217'].version_of(z) == (name if name != '2.2.20' else None), name

baseline = '1b9a3489ca364ed5ffb159fdbcce4b1408589d22c290e1286d5e64a439ef27ef'
assert tam['UPGRADE222'] == ('2.2.1-lemmylevni', '2.2.2-lemmylevni')
assert tam['CONTROL_API222'] == ('LemmyAmdRead222',)
flow = (root / '.github/workflows/lemmylevni-2.yml').read_text()
for key in ('ONCEKI_SHA: ' + baseline, 'ONCEKI_ZIP: Lemmylevni-2.2.1-Tam-Kurulum.zip',
            'YENI_SURUM: 2.2.2-lemmylevni', 'ONCEKI_ETIKET: lemmylevni-2.2.1\n',
            '-Version 2.2.2-lemmylevni -Name Lemmylevni-2.2.2', 'work/lemmylevni-2.2.2'):
    assert key in flow, key
assert baseline in (root / 'tests/lemmylevni2/installer_test.ps1').read_text()
assert "'LemmyAmdRead222'" in (root / 'lemmylevni/Kur.ps1').read_text(encoding='utf-8-sig')
assert 'VER_LEMMYLEVNI_VERSION "2.2.2"' in (root / 'OptiScaler/resource.h').read_text()
assert (root / 'lemmylevni/OKU.md').read_text().startswith('# Lemmylevni 2.2.2\n')
print('PASS 2.2.2 full installer, pinned 2.2.1 upgrade and AMD counters')
