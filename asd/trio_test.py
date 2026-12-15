"""Kit 5 CI. Synthetic WARP controls only, no physical GPU conclusions."""
from collections import Counter
from decimal import Decimal
from itertools import combinations, permutations
from pathlib import Path
from statistics import median
import os
import re
import shutil
import subprocess
import sys

import auto_test as harness
from kit_build import digest, require


ROOT = harness.ROOT = Path('Kontrol 5 Türkçe').resolve()
MARK = harness.MARK = ROOT/'ASD-KURTARMA-5.txt'
harness.reports = lambda: set(ROOT.glob('ASD-SONUC-5*.txt'))
MODES = ('--ci-warp', '--ci-swap')
BANKS = range(3)


def check_order(raw):
    lines = raw.splitlines()
    calls = [s for s in lines if s.startswith('KIT TRIO ')]
    require(len(calls)==384, 'K5 incomplete calls')
    pattern = re.compile(r'KIT TRIO seq=(\d+) group=(\d+) slot=([0-3]) bank=([0-2]) us=(\d+\.\d{3}) '
                         r'registered=0 made=1 miss=0 total=0 unknown=1 valid=1')
    orders = [{} for _ in range(4)]
    first = [[],[],[]]
    schedule = []
    for pos, line in enumerate(calls):
        m = pattern.fullmatch(line)
        require(m, ('K5 malformed WARP observation',pos,line))
        seq,group,slot,bank = map(int,m.groups()[:4])
        if pos%12==0:
            current = group
            require(group<32 and group not in orders[0], ('K5 duplicate or invalid group',group))
        require(seq==pos and group==current and slot==pos%12//3, ('K5 sequence',pos))
        orders[slot].setdefault(group,[]).append(bank)
        schedule.append((group,slot,bank))
        if slot==0:
            first[bank].append(Decimal(m[5]))
    for slot,groups in enumerate(orders):
        require(set(groups)==set(range(32)), ('K5 missing group',slot))
        for group,order in groups.items():
            require(sorted(order)==list(BANKS), ('K5 missing bank',slot,group))
        counts = Counter(map(tuple,groups.values()))
        require(all(counts[p] in (5,6) for p in permutations(BANKS)), ('K5 permutations',slot,counts))
        for position in BANKS:
            ranks = Counter(order[position] for order in groups.values())
            require(all(10<=ranks[b]<=12 for b in BANKS), ('K5 position',slot,position,ranks))
        for left,right in combinations(BANKS,2):
            leads = [g for g,order in groups.items() if order.index(left)<order.index(right)]
            require(len(leads)==16 and Counter(g%4 for g in leads)=={r:4 for r in range(4)},
                    ('K5 precedence by root',slot,left,right))
    require(sum(line.startswith('K5 FIRST ') for line in lines)==3, 'K5 extra first-call report')
    for bank,times in enumerate(first):
        expected = f'K5 FIRST bank={bank} n=32 median_us={median(times):.4f} ge4000={sum(t>=4000 for t in times)}'
        require(lines.count(expected)==1, ('K5 first-call summary',bank))
    print('K5 ORDER groups=32 first_per_bank=32 variants_per_bank=96 triples=128 '
          'orders_per_slot=6 precedence=16:16 per_root=4:4 unknown=384')
    return schedule


def check_trial(raw,selected):
    lines = raw.splitlines()
    trial = f'K5 TRIAL path=A selected={selected} other={1-selected} uncompiled=2'
    for marker in ('K5 OUTPUTS same_compiler_abi_profile=1 distinct_sodb=1 distinct_psdb=1','K3 INTEGRITY files=200 reader_copies=2 ok','K3 CI interrupt_cleanup=ok',
                   'K3 CI no_target_cleanup=ok','K3 CI rejected_wrong_path_bank_component=3',
                   'K3 CI late_writer=blocked',trial,'KIT TRIPLES calls=384 groups=32 stable=1 conflicts=0',
                   'K5 SUMMARY groups=32 calls=384 registered=0 conflicts=0 state=WARP_ONLY',
                   'K3 FINAL apps=0','K3 CLEAN temporary_directory_removed=1','K3 END exit=0'):
        require(lines.count(marker)==1, marker)
    require('K3 ERROR step=sealed' in raw,'K5 seal')
    for marker,count in [('K3 ADDED',1),('K3 VERIFIED',2),('K3 CLEAN verified=1',4),
                         ('K3 REMOVED count=1',3),('KIT PSDB size=',2),('KIT COMPILE pso=128 ',2),
                         ('KIT TRIPLES ',1),('K5 TRIAL ',1),('K5 SUMMARY ',1)]:
        require(raw.count(marker)==count,(marker,raw.count(marker)))
    commands = [s for s in lines if s.startswith('KIT EXEC ')]
    compiles = [s for s in commands if ' compile ' in s]
    require(len(compiles)==2 and all(' --plugin ' in s and
            s.endswith(fr' b{b}\128.sodb b{b}\128.psdb') for b,s in enumerate(compiles)),
            ('K5 unexpected compiler inputs',compiles))
    additions = [s for s in commands if s.startswith('KIT EXEC manager.exe add ') and s.endswith(' ci')]
    require(len(additions)==1 and additions[0].startswith(f'KIT EXEC manager.exe add A default {selected} '),
            ('K5 wrong registration',additions))
    readers = [s for s in commands if 'lab.exe' in s]
    require(readers==[r'KIT EXEC A\lab.exe warp-info',r'KIT EXEC A\lab.exe warp-measure'],
            ('K5 unexpected consumer run',readers))
    require(raw.index(readers[0]) < raw.index(compiles[0]) < raw.rindex('KIT PSDB size=') <
            raw.index(additions[0]) < raw.index('K3 ADDED') < raw.rindex('K3 VERIFIED') <
            raw.index(trial) < raw.index(readers[-1]) < raw.index('KIT TRIO ') < raw.index('KIT TRIPLES ') <
            raw.rindex('K3 REMOVED count=1') < raw.index('K3 FINAL apps=0'), 'K5 registration lifetime')
    print('\n'.join(s for s in lines if s.startswith(('K5 ','KIT TRIPLES '))))
    return check_order(raw)


def recovery(sealed):
    """Stop with a real test registration, on either side of the seal rename."""
    staged = harness.launch(['--ci-journal'],0)
    require('K3 CI journal_only=1' in staged and 'KIT TRIO ' not in staged and MARK.exists(),
            'K5 recovery preparation')
    name = MARK.read_text(encoding='ascii')
    require(re.fullmatch('ASDT[0-9a-f]{32}',name),'K5 journal name')
    folder = Path(os.environ['TEMP'])/name
    manager = folder/'manager.exe'
    src,dst = folder/'seal.pending',folder/'sealed.txt'
    require(src.read_bytes()==name.encode('ascii') and not dst.exists() and
            digest(manager)==digest(ROOT/'Veri/manager.exe'),'K5 seal preparation')
    try:
        if sealed:
            match = re.search(r'KIT COMPILE pso=128 abi=(\d+) target_ok=True compiler=[0-9.]+ profile=([0-9.]+)',staged)
            require(match,'K5 hosted compiler identity')
            command = ['add','A','default','1',*match.groups(),'ci']
        else:
            command = ['interrupt']
        proc = subprocess.run([str(manager),*command],cwd=folder,capture_output=True,timeout=40)
        require(proc.returncode==(0 if sealed else 37) and
                (b'K3 ADDED' if sealed else b'K3 INTERRUPT after-application') in proc.stdout,
                'K5 simulated stop')
        if sealed:
            src.rename(dst)
            late = subprocess.run([str(manager),'interrupt'],cwd=folder,capture_output=True,timeout=40)
            require(late.returncode==14 and b'K3 ERROR step=sealed' in late.stdout,'K5 seal enforcement')
            log = harness.launch([],0,b'\r\n')
        else:
            log = harness.cleanup()
        for marker in ('K3 RECOVERED','K3 REMOVED count=1','K3 FINAL apps=0',
                       'K3 CLEAN temporary_directory_removed=1'):
            require(log.count(marker)==1,('K5 recovery',marker))
        require('KIT TRIO ' not in log and 'KIT PACKAGE' not in log and
                not MARK.exists() and not folder.exists(),'K5 recovery residue')
    finally:
        if MARK.exists() and manager.is_file():
            for op in ('remove','empty'):
                subprocess.run([str(manager),op],cwd=folder,timeout=40,check=True)
    print(f'K5 RECOVERY sealed={int(sealed)} full_component={int(sealed)} '
          f'auto_start={int(sealed)} removed=1 remaining=0 measured=0')


def main():
    print('K5 START')
    symbols = Path('trio-object.txt').read_bytes().replace(b'\0',b'').decode('ascii',errors='ignore')
    calls = [s for s in symbols.splitlines() if 'UNDEF' in s and 'External' in s and 'D3D12' in s]
    require(any('D3D12CreateDevice' in s for s in calls) and
            not any('D3D12GetInterface' in s for s in calls),'K5 reader interface')
    names = {'TEST-BASLAT.exe','OKU.txt','Veri/manager.exe','Veri/lab.exe',
             'Veri/b0/128.sodb','Veri/b1/128.sodb'}
    names.update(f'Veri/b0/shaders/gfx6_ext{i}.rs' for i in range(4))
    names.update(f'Veri/b0/shaders/{stage}6_ext{i}.bin' for stage in ('vs','ps') for i in range(96))
    source = Path('out5')
    require({f.relative_to(source).as_posix() for f in source.rglob('*') if f.is_file()}==names,
            'K5 payload inventory')
    shutil.copytree(source,ROOT)
    harness.launch([],0,b'n\r\n')
    # With no journal, cleanup is a no-op. Reject both CI switches outside hosted runners.
    for flag in ('--temizle','--ci-journal',*MODES):
        proc = subprocess.run([str(ROOT/'TEST-BASLAT.exe'),flag],cwd=ROOT,input=b'',capture_output=True,
                              timeout=30,env={**os.environ,'RUNNER_ENVIRONMENT':'self-hosted'})
        require(proc.returncode==(0 if flag=='--temizle' else 3), ('K5 mode gate',flag))
    require(not harness.reports() and not MARK.exists(),'K5 cancellation or mode gate')
    for filename in ('b1/128.sodb','b0/shaders/ps6_ext95.bin'):
        fixture = ROOT/'Veri'/filename
        original = fixture.read_bytes()
        try:
            fixture.write_bytes(original+b'test')
            bad = harness.launch([],1,b'e\r\n\r\n')
            require('K3 ERROR' in bad and 'KIT PACKAGE' not in bad and 'KIT EXEC' not in bad
                    and 'K3 CLEAN temporary_directory_removed=1' in bad and not MARK.exists(),
                    ('K5 integrity gate',filename))
        finally:
            fixture.write_bytes(original)
    absent = harness.launch([],2,b'e\r\n\r\n')
    require('KIT SKIP no local' in absent and 'KIT EXEC manager.exe' not in absent and
            'K3 CLEAN temporary_directory_removed=1' in absent and not MARK.exists(),'K5 hardware gate')
    initial = {f:digest(f) for f in harness.reports()}
    require(len(initial)==3, 'K5 missing negative reports')
    schedules = []
    for selected,flag in enumerate(MODES):
        raw = harness.launch([flag],0)
        require(not MARK.exists(), 'K5 journal after WARP')
        schedules.append(check_trial(raw,selected))
        require(all(digest(f)==h for f,h in initial.items()), 'K5 overwritten report')
        initial = {f:digest(f) for f in harness.reports()}
    require(len(initial)==5 and schedules[0]==schedules[1], 'K5 reports or schedule changed')
    for sealed in (False,True):
        recovery(sealed)
    require(len(harness.reports())==9 and all(digest(f)==h for f,h in initial.items()),
            'K5 recovery report collision')
    for name in names:
        require(digest(source/name)==digest(ROOT/name), ('K5 packaged data changed',name))
    print('K5 PASS warp_only=1 measured_processes=2 calls=768 negatives=verified remaining=0')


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
