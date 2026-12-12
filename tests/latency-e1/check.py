import csv
from pathlib import Path

files = list(Path('.').glob('XeFG-*.csv'))
assert len(files) == 1
sides = {'proxy': {}, 'host': {}}
armed = jumps = interrupted = background = applied = 0
with files[0].open() as f:
    for r in csv.DictReader(f):
        n = int(r['id'])
        assert int(r['generation']) == 1 + n // 1741 and int(r['drops']) == 0
        side = sides[r['side']]
        assert n not in side and int(r['t2']) >= int(r['t1']) > 0
        mode = int(r['v0'])
        assert mode in (1, 3, 5)
        side[n] = mode
        if r['side'] == 'proxy':
            assert int(r['v3']) == 1 and int(r['t6']) >= int(r['t5']) > 0
            if int(r['v11']) or not int(r['v10']):
                assert not int(r['v9']) and not int(r['v4']) and not int(r['v5'])
            if n%1009==0:
                assert int(r['v11'])
                interrupted += 1
            if n%1601<12:
                assert not int(r['v10'])
                background += 1
            if int(r['v9']):
                applied += 1
                assert mode == 3 and int(r['v8']) and int(r['t4']) >= int(r['t3']) > 0
            armed += int(r['v5']) > 0
        else:
            assert int(r['v13']) == n and int(r['v14']) == [2,3,4,6,8][(n // 1201) % 5]
            assert int(r['v18']) == (n % 911 == 0)
            jumps += int(r['v18'])
host, proxy = sides['host'], sides['proxy']
for n in host.keys() ^ proxy.keys():
    assert n % 600 == 1, n
pairs = host.keys() & proxy.keys()
assert all(host[n] == proxy[n] for n in pairs)
assert len(pairs) > 15000 and jumps > 10
print('Matched',len(pairs),'transition-only unpaired',len(host.keys()^proxy.keys()),'positive budgets',armed,'counter jumps',jumps)

assert interrupted>8 and background>50 and applied>0
print('Interrupted',interrupted,'background',background,'applied',applied,'unexpected holds',0)
