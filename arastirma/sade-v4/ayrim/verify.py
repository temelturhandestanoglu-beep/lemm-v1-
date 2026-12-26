"""Check unaltered controls, structure, corrupted captures, and cross-suite reproducibility."""
from pathlib import Path
import sys,hashlib,tempfile,json
from statistics import mean
import numpy as np
import records as r
from results import D,load,report
sys.path.insert(0,str(D.parent/'bagimsiz'))
from directional import combine
sys.path.pop(0)
from candidates import batch
def require_rejection(fn):
    try:fn()
    except (ValueError,AssertionError,KeyError,IndexError):return
    raise AssertionError('invalid record survived')
def corrupt():
    path=r.EV/'first-base.txt'
    source=path.read_text().splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/path.name
        f.write_text(path.read_text())
        r.read('first','base',tmp)
        def bad(data):
            f.write_text('\n'.join(data)+'\n')
            require_rejection(lambda:r.read('first','base',tmp))
        bad(source[:-1]);bad(source+source[-1:])
        for txt,n,x in [('RROW flat walk30 pulse4',4,'1'),('RROW flat walk30 pulse4',10,'1.875'),
                ('AAGE flat walk60 V3',4,'nan'),('AROW tint walk60 pulse4',6,'1'),
                ('AROW flat walk30 dim',8,'11'),('ILOCK 1',3,'1'),('ALOCK 2',5,'1'),
                ('AROW colour rise V3',9,'0.99'),('RROW dark rise chroma',4,'inf'),('KROW 0 30 V3',7,'1.35'),
                ('PROW 0.125 V3',5,'1.0'),('IROW V3 spill',6,'1.3'),('ADONE',1,'2879'),('KPART 30 V3',3,'-1'),('KPART 60 pulse4',8,'9999999'),
                ('KPART 45 dim',2,'bogus'),('KPART 90 muted',4,'999999')]:
            lines=source[:]
            i=next(j for j,v in enumerate(lines) if v.startswith(txt+' '))
            p=lines[i].split();assert p[n]!=x;p[n]=x;lines[i]=' '.join(p)
            bad(lines)
    print('Rejected 19 negative controls')
names=['V3',*(v for z in r.variants.values() for v in z)]
def previous(s):
    return json.loads((D.parent/'bagimsiz/evidence'/(s+'.json')).read_text())
def cpu():
    d=load('directional')
    assert d['names']==names
    for data in ['directional','boundary','still','cost','flicker','noise','colour_stress','realtex','continuous']:
        json.dumps(load(data),allow_nan=False)
    assert d['hash']['candidate']==hashlib.sha256((D/'candidates.py').read_bytes()).hexdigest()
    pairs=[v for group in d['cases'].values()for v in group.values()]
    assert d['counts']['pairs']==len(pairs)==56 and d['mean']==combine(pairs)
    assert d['counts']['impulses_per_type']==416
    assert d['impulses']==combine(list(d['impulse_cases'].values()))
    assert all(len(v)==7 for v in d['cases'].values())
    for label,states in d['by_color'].items():assert states==combine([v[label]for v in d['cases'].values()])
    q=load('boundary')
    assert set(q)=={'X','A','uniform','both'}
    for vals in q.values():
        assert set(vals)==set(names[1:])
        assert all(t['n']==41472 and 0<=t['above1']<=t['tint']<=t['n'] for t in vals.values())
    assert all(v[m]['peak8']==0 and v[m]['tint']==0 for v in q.values() for m in names[1:])
    old=previous('directional')
    for mode in ('raw','rounded'):
        for col in ('old','overshoot','rms','away','color'):
            for m in ['V3','pulse4']:
                assert abs(d['mean'][mode][col][names.index(m)]-old['mean'][mode][col][old['names'].index(m)])<1e-10
    e=load('extra')
    assert names==e['names'] and len(e['by_color'])==12
    assert not set(map(tuple,e['deltas'].values()))&set(map(tuple,d['deltas'].values()))
    assert all(len(v)==17 and v[0]==0 and max(v)<=96 for v in e['worse'].values())
    z=load('transitions')
    assert z['counts']['pairs']==36 and z['counts']['steps']==960 and z['names']==names
    assert z['mean']==combine([v for group in z['cases'].values() for v in group.values()])
    assert z['hash']['candidate']==d['hash']['candidate']
    w=load('spectrum')
    assert w['names']==names and w['n']==160
    cases=[v for group in w['samples'].values()for v in group.values()]
    assert len(cases)==160 and w['mean']==combine(cases)
    for mode,data in w['worse'].items():
        for col,arr in data.items():
            assert arr==[sum(v[mode][col][j]>v[mode][col][0]+1.e-10 for v in cases)for j in range(17)]
    for lab in [w,z,e]:json.dumps(lab,allow_nan=False)
    still=load('still')
    assert len(still)==3
    for style,groups in still.items():
        assert len(groups)==4
        for phase,t in groups.items():
            assert set(t)==set(names+['second'])
            assert all(v['count']==373248 and v['dark_count']>0 and v['worse']<=32 for v in t.values())
            for key in ('N3','N1','color','dark','horizontal','edge'):
                assert abs(t['V3'][key]-previous('still')[style][phase]['V3'][key])<1.e-10
            assert t['pulse4']==previous('still')[style][phase]['pulse4']
            for m in names[1:]:
                if t[m]['clip8']>0:print('Additional clipping',style,phase,m,t[m]['clip8'])
    for label,n in [('flicker',1584),('noise',1440),('colour_stress',1824),('realtex',6720)]:
        a,b=load(label),previous(label)
        assert a['names']==names and a['counts']['steps']==n
        if label=='realtex':assert a['coords']==b['coords'] and a['inputs']==b['inputs']
        for k,z in a['mean'].items():
            u=b['mean'][k]
            if label in ('flicker','colour_stress'):
                v=next(iter(z));z,u=z[v],u[v]
            for col in ('level','away','rounded_away','step','last'):
                for m in ('V3','pulse4'):
                    assert abs(z[col][names.index(m)]-u[col][b['names'].index(m)])<1.e-10,(label,k,col,m)
            if k in ('hold','integer','integer_xy','neutral','static_rgb'):assert max(z['step'])<1e-9
    c=load('continuous')
    assert c['length']==4096 and c['methods']==names and len(c['results'])==4
    for v in c['results'].values():assert sum(z['n'] for k,z in v.items() if not k.endswith(('_halo','_affected')))==4093
    for met,vals in c['mean'].items():
        assert abs(vals[0]-previous('continuous')['mean'][met][0])<1e-10
        for i,z in enumerate(vals):assert abs(z-mean(v[met]['rms'][i] for v in c['results'].values()))<1.e-10
    cost=load('cost')
    assert set(cost)==set(m.lower() for m in names)
    for variant,stats in cost.items():
        for mode in ('base','perf'):
            for key in ('image_reads','image_writes','barriers'):assert stats[mode][key]==cost['v3'][mode][key]
        if variant!='v3':
            assert stats['clean_checked'] and stats['fault_checked']
            for build in ('clean','fault'):
                path=D/'static'/(variant+'_'+build)/'shadercheck.json'
                if path.exists():
                    proof=json.loads(path.read_text())
                    assert not proof['failures']
                    if build=='clean':assert stats['source']==proof['sources']['candidate']['input_sha']
    assert cost['pulse4']['source']==previous('cost')['pulse4']['source']
    print('CPU, previous controls and compiled shader records consistent.')
def vulkan():
    corrupt()
    part=r.breakdown()
    assert len(part)==136
    for k,v in part.items():
        assert abs(v['edge_weight']- {30:.0675,45:.1032,60:.1376,90:.2064}[k[1]])<.0002
    a=r.combine()[-1]
    assert list(a)==names
    for m,rows in a.items():
        for k,d in rows.items():
            if k[-1]=='fall':
                for c in ['first6','away','chroma',*r.AGES]:assert d[c]==rows[k[0],k[1],'flash6'][c],(m,k,c)
            if k[-1] in r.light and k[1:]!=('dark','rise'):
                if m=='V3':assert max(d[age] for age in r.AGES[2:])==0.
                if any(d[age] for age in r.AGES[2:]):
                    print('Nonzero light residual beyond frame 2',m,k,[d[age] for age in r.AGES[2:]])
    z=report()
    for m in names:
        assert z['light'][m]['first6']['n']==24 and z['light18'][m]['first6']['n']==18
        assert z['dark'][m]['trail']['n']==8 and z['pan'][m]['temporal']['n']==12
    if (r.EV/'scores.json').exists():assert load('scores')==json.loads(json.dumps(z))
    print('Vulkan measurements passed structural checks')
if __name__=='__main__':
    if '--cpu' not in sys.argv:vulkan()
    if '--gpu' not in sys.argv:cpu()
