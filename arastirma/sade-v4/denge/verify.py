"""Check the integrity of the study. A clean check does not qualify any candidate."""
from pathlib import Path
from statistics import mean
from summary import load,D,report
import score,json,hashlib,math,tempfile,sys
def confirm():
    images,flicker,real,ab,stream,cost=[load(x) for x in ('image','flicker','realtex','ablation','stream','cost')]
    names=['V3','weave',*[m for row in score.variants.values() for m in row]]
    assert flicker['names']==real['names']==names and ['V3','hybrid']+names[1:]==stream['methods']
    assert flicker['counts']==dict(streams=40,pairs=16,steps=1584,scored=1056,pixels=928)
    assert real['counts']==dict(steps=6720,transitions=4080,pixels=928,pairs=80,streams=160)
    for x in [flicker,real,ab,stream,images]:json.dumps(x,allow_nan=False)
    assert len(real['coords'])==10 and len(real['inputs'])==5
    for file,key in [('proxy.py','candidate'),('flicker_cpu.py','script'),('ablation.py','ablation'),('evidence/flicker.json','baseline')]:
        assert hashlib.sha256((D/file).read_bytes()).hexdigest()==ab['hash'][key],file
    for label in ['hold','integer']:
        assert max(flicker['mean'][label]['three']['step'])<1e-9
        assert max(real['mean'][label]['step'])<1e-9
    assert ab['conditions']==4 and ab['scored']==24
    for nm in ('calm','V3','weave'):
        for k in ['away','level','rounded_away']:
            assert abs(ab['mean'][k][ab['names'].index(nm)]-flicker['mean']['sat']['three'][k][names.index(nm)])<1e-12
    assert len(images)==3
    for style,im in images.items():
        for key in names:
            assert im[key]['N3']<im['V3']['N3'] or key=='V3'
            assert sum(im[key][k]['pixels'] for k in ('dark','transition','lit'))==373248
    winners=[m for m in names if all(i[m]['N3']<=i['hybrid']['N3'] and i[m]['dark']['rms']<=i['hybrid']['dark']['rms'] for i in images.values())]
    assert winners==['weave','calm','balance'],winners
    col=load("colour")
    assert col.keys()==images.keys()
    for style,sets in col.items():
        assert set(sets)=={'2','3'}
        for key in images[style]:
            assert abs(sets['3'][key]['N3']-images[style][key]['N3'])<1e-10
            assert abs(sets['3'][key]['dark']-images[style][key]['dark']['rms'])<1e-10
        for g in sets.values():
            for met in ('N3','dark','color'):assert g['balance'][met]<g['hybrid'][met]
            assert g['calm']['color']>g['hybrid']['color']
            for rec in g.values():assert 0<=rec['worse']<=32
    assert len(stream['results'])==4 and stream['length']==4096
    for r in stream['results'].values():
        assert sum(row['n'] for k,row in r.items() if not k.endswith(('_halo','_affected')))==4093
    for k,line in stream['mean'].items():
        assert len(line)==len(names)+1
        for i,v in enumerate(line):
            assert abs(mean(z[k]['rms'][i] for z in stream['results'].values())-v)<1e-11
    cost['V3']=cost.pop('v3')
    assert set(cost)==set(names)
    for key in names:
        for mode in ['base','perf']:
            for c in ['image_reads','image_writes','barriers']:
                assert cost[key][mode][c]==cost['V3'][mode][c]
        if key not in score.controls:assert cost[key]['clean_checked'] and cost[key]['fault_checked']
    print('CPU, image and shader checks passed. Overall and dark N3 screen:',winners)
def corruption():
    orig=(score.EV/'dc-base.txt').read_text().splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        path=d/'dc-base.txt'
        checks=0
        def reject(lines):
            nonlocal checks
            path.write_text('\n'.join(lines)+'\n')
            try:score.read('dc','base',folder=d)
            except (AssertionError,ValueError,KeyError): checks+=1
            else:raise RuntimeError('corrupted rows accepted')
        path.write_text('\n'.join(orig)+'\n');score.read('dc','base',folder=d)
        reject(orig[:-1]);reject(orig+orig[-1:])
        for pat,index,value in [('RROW flat walk30 split',4,'1'),('RROW flat walk30 split',10,'0.9281'),
                ('AAGE flat walk60 V3',4,'nan'),('AROW tint walk60 split',6,'1'),
                ('AROW flat walk30 band',8,'55'),('ILOCK 1',3,'1'),('ALOCK 2',5,'1'),
                ('AROW colour rise V3',9,'0.99'),('RROW dark rise weave',4,'inf'),('KROW 0 30 V3',7,'1.35'),
                ('PROW 0.125 weave',5,'1.0'),('IROW V3 spill',6,'1.3'),('ADONE',1,'2879')]:
            lines=orig[:]
            i=next(j for j,v in enumerate(lines) if v.startswith(pat+' '))
            f=lines[i].split();assert f[index]!=value;f[index]=value;lines[i]=' '.join(f)
            reject(lines)
        print('rejected',checks,'corrupted inputs')
if __name__=='__main__':
    confirm()
    if '--cpu-only' not in sys.argv:
        out=report();corruption()
        if (score.EV/'scores.json').exists():assert load('scores')==json.loads(json.dumps(out))
        assert all(z['first6']['n']==24 for z in out['light'].values())
        assert all(z['trail']['n']==8 for z in out['dark'].values())
        assert all(z['temporal']['n']==12 for z in out['pan'].values())
        assert all(z['away']['n']==4 for z in out['flat_walk'].values())
        inj,pan,w,a=score.combine()
        for m in ('calm','balance','bound'):
            for key,row in a[m].items():
                if key[1]=='flat':
                    assert all(v==a['V3'][key][c] for c,v in row.items() if c!='delta_scene'),(m,key)
            for key,row in w[m].items():
                if key[1]==0:
                    assert all(v==w['V3'][key][c] for c,v in row.items() if c not in ('amplitude','even','fg','odd','pairs')),(m,key)
        print('all six GPU-API logs validated, 46,656 study-frame evaluations, including controls')
