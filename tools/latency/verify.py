from pathlib import Path
import csv
paths=list(Path('.').glob('XeFG-*.csv'))
assert len(paths)==1
with paths[0].open() as f:
    rows=list(csv.DictReader(f))
assert len(rows)==798,len(rows)
for side in ('host','proxy'):
    selected=[r for r in rows if r['side']==side]
    assert [int(x['id']) for x in selected]==list(range(2,401))
    for x in selected:
        assert int(x['generation'])==7 and int(x['drops'])==0
        assert int(x['t2'])>=int(x['t1'])>0
        if side=='proxy':
            assert int(x['v8'])==int(int(x['id'])!=50)
            assert int(x['v3'])==1 and int(x['t6'])>=int(x['t5'])>0
        else:
            assert int(x['v18'])==int(int(x['id'])==9)
            assert int(x['v16'])-int(x['v17'])==2
            assert int(x['v14'])==2 and int(x['v13'])==int(x['id'])
print("399 paired QPC records, exact generation, no missing or duplicate IDs")
