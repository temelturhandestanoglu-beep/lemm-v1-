"""Audit per-frame attribution against the separate paired diagonal trial."""
from diagonal import D,NAMES,sha
from summary import read
import diacheck

def check():
    scores=diacheck.check()
    base=read('diagonal')['samples']
    evidence=read('attribution')
    assert evidence['frames']==864 and evidence['fields']=='both_small output_only input_only both_large equal grow shrink output_magnitude'.split()
    for p,h in evidence['inputs'].items():assert sha(D/p)==h
    r=evidence['samples']
    assert r.keys()==base.keys()
    out={}
    for name in NAMES[1:]:
        parts={key:[0]*8 for key in ('all','first','stop','moving')}
        for net,cases in r.items():
            assert cases.keys()==base[net].keys()
            for k,methods in cases.items():
                assert list(methods)==NAMES[1:]
                old=base[net][k][name]
                values=methods[name]
                assert len(values)==11
                for t,(row,ref) in enumerate(zip(values,methods['settle'],strict=True),1):
                    assert len(row)==8 and all(type(v)==int and v>=0 for v in row)
                    assert sum(row[:4])==sum(row[4:7])==sum(ref[:4])
                    assert row[2]+row[3]==ref[2]+ref[3]
                    for key in ('all','first' if t==1 else 'stop' if t in (7,8) else 'moving'):
                        for j,v in enumerate(row):parts[key][j]+=v
                assert sum(v[1]+v[3]for v in values)==old['new']
                assert sum(v[7]for v in values)==old['v3_stable']['sum']
                assert sum(sum(v[:4])for v in values)==old['v3_stable']['count']
        assert parts['all'][1]+parts['all'][3]==scores[name]['new']['value']
        out[name]=parts
    return out

def table():
    rows=['| Yöntem | Girişte büyük, çıkışta küçük | Yalnız çıkışta büyük | İkisinde de büyük | Çıkış toplamı | İlk geçişte | Duruşta |',
          '|---|---:|---:|---:|---:|---:|---:|']
    def total(r):return r[1]+r[3]
    for name,parts in check().items():
        a=parts['all']
        values=(a[2],a[1],a[3],total(a),total(parts['first']),total(parts['stop']))
        rows.append('| '+name.capitalize()+' | '+' | '.join(format(i,',').replace(',','.')for i in values)+' |')
    return '\n'.join(rows)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    body=table()
    print(body)
    assert body in (D/'ATTRIBUTION.md').read_text()
