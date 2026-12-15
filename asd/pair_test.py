"""Kit 4 tests on a disposable WARP runner. No hardware results are inferred."""
from decimal import Decimal
from pathlib import Path
from statistics import median
import os
import re
import shutil
import sys

import auto_test as harness
from kit_build import digest, require


ROOT = harness.ROOT = Path('Kontrol 4 Türkçe').resolve()
MARK = harness.MARK = ROOT/'ASD-KURTARMA-4.txt'
harness.reports = lambda: set(ROOT.glob('ASD-SONUC-4*.txt'))


def check_order(text):
    lines = [line for line in text.splitlines() if line.startswith('KIT PAIR ')]
    require(len(lines)==256, 'K4 incomplete calls')
    pattern = re.compile(r'KIT PAIR seq=(\d+) group=(\d+) slot=([0-3]) arm=([01]) us=(\d+\.\d{3}) '
                         r'registered=0 made=1 miss=0 total=0 unknown=1 valid=1')
    leaders = []
    first = [[],[]]
    for pos, line in enumerate(lines):
        m = pattern.fullmatch(line)
        require(m, ('K4 malformed WARP observation', pos, line))
        seq, group, slot, arm = map(int, m.groups()[:4])
        if slot==0:
            first[arm].append(Decimal(m[5]))
        if pos % 8 == 0:
            leaders.append((group,arm))
        first_group, first_arm = leaders[-1]
        require(seq == pos and group == first_group and slot == (pos % 8)//2 and
                arm == (first_arm ^ (slot & 1) ^ (pos & 1)), ('K4 pair order', pos))
    require({group for group,_ in leaders}==set(range(32)), 'K4 duplicated or missing group')
    for i in range(0,32,8):
        block = {(group % 4, arm) for group,arm in leaders[i:i+8]}
        require(len(block)==8, ('K4 root and arm imbalance',i))
    for arm, times in enumerate(first):
        expected = f'K4 FIRST arm={arm} n=32 median_us={median(times):.4f} ge4000={sum(t>=4000 for t in times)}'
        require(text.splitlines().count(expected)==1, ('K4 first-call summary',arm))
    print('K4 ORDER groups=32 first_per_arm=32 paired_slots=128 balanced_blocks=4 unknown=256')


def main():
    print('K4 START')
    symbols = Path('pair-object.txt').read_bytes().replace(b'\0',b'').decode('ascii',errors='ignore')
    calls = [s for s in symbols.splitlines() if 'UNDEF' in s and 'External' in s and 'D3D12' in s]
    require(any('D3D12CreateDevice' in s for s in calls) and
            not any('D3D12GetInterface' in s for s in calls),'K4 reader interface')
    shutil.copytree('out4',ROOT)
    harness.launch([],0,b'n\r\n')
    require(not harness.reports() and not MARK.exists(),'K4 cancellation')
    # Last control shader must be authenticated just like the included arm.
    fixture = ROOT/'Veri/b0/shaders/ps6_ext63.bin'
    original = fixture.read_bytes()
    try:
        fixture.write_bytes(original+b'test')
        bad = harness.launch([],1,b'e\r\n\r\n')
        require('K3 ERROR' in bad and 'KIT PACKAGE' not in bad and 'KIT EXEC' not in bad
                and 'K3 CLEAN temporary_directory_removed=1' in bad,'K4 integrity gate')
    finally:
        fixture.write_bytes(original)
    absent = harness.launch([],2,b'e\r\n\r\n')
    require('KIT SKIP no local' in absent and 'KIT EXEC manager.exe' not in absent and
            'K3 CLEAN temporary_directory_removed=1' in absent and not MARK.exists(),'K4 hardware gate')
    raw = harness.launch(['--ci-warp'],0)
    for line in ('K3 INTEGRITY files=135 reader_copies=2 ok','K3 CI interrupt_cleanup=ok',
                 'K3 CI no_target_cleanup=ok','K3 CI rejected_wrong_path_bank_component=3',
                 'K3 CI late_writer=blocked','K3 ERROR step=sealed','K4 TRIAL path=A workload=0',
                 'KIT PAIRED calls=256 groups=32 stable=1 conflicts=0',
                 'K4 SUMMARY groups=32 calls=256 registered=0 conflicts=0 state=WARP_ONLY',
                 'K4 FIRST arm=0','K4 FIRST arm=1','K3 FINAL apps=0','K3 CLEAN temporary_directory_removed=1'):
        require(line in raw, line)
    for marker,count in [('K3 ADDED',1),('K3 VERIFIED',2),('K3 CLEAN verified=1',4),
                         ('K3 REMOVED count=1',3),('KIT PSDB size=',1),('KIT PAIRED ',1)]:
        require(raw.count(marker)==count,(marker,raw.count(marker)))
    readers = [s for s in raw.splitlines() if s.startswith('KIT EXEC ') and 'lab.exe' in s]
    require(readers==[r'KIT EXEC A\lab.exe warp-info',r'KIT EXEC A\lab.exe warp-measure'],
            'K4 unexpected consumer run')
    require(raw.index('K3 ADDED') < raw.rindex('K3 VERIFIED') < raw.index(readers[-1]) <
            raw.index('KIT PAIRED ') < raw.rindex('K3 REMOVED count=1') < raw.index('K3 FINAL apps=0'),
            'K4 unexpected registration lifetime')
    check_order(raw)
    print('\n'.join(s for s in raw.splitlines() if s.startswith(('K4 ','KIT PAIRED '))))
    require(not MARK.exists() and len(harness.reports())==3 and
            (ROOT/'ASD-SONUC-4.txt').read_text(encoding='utf-8-sig')==bad,'K4 cleanup or report collision')
    for src in Path('out4').rglob('*'):
        if src.is_file():
            require(digest(src)==digest(ROOT/src.relative_to('out4')), 'K4 packaged data changed')
    print('K4 PASS warp_only=1 measured_processes=1 calls=256 negatives=verified remaining=0')


if __name__=='__main__':
    require(os.name=='nt' and os.environ.get('GITHUB_ACTIONS')=='true' and
            os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and
            os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','hosted research job only')
    if sys.argv[1:]==['cleanup']:
        harness.cleanup()
    elif len(sys.argv)==1:
        try:
            main()
        finally:
            harness.cleanup()
    else:
        raise SystemExit('mode')
