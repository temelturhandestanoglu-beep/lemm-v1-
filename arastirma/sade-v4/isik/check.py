"""Assert the evidence, even where the candidates failed. No acceptance is inferred."""
from pathlib import Path
import json,math,sys
from statistics import mean
import report
D=Path(__file__).resolve().parent
def load(s):return json.loads((D/(s+'.json')).read_text())
def near(a,b):assert abs(a-b)<1e-9,(a,b)
def cpu():
    tests=load('light'); alt=load('advance')
    l=load('long'); a=load('advance-long')
    for n in (l,a):
        assert n['length']==4096 and len(n['results'])==4
        for stream in n['results'].values():
            assert sum(x['n'] for k,x in stream.items() if not k.endswith(('_halo','_affected')))==4093
        for metric,vals in n['mean'].items():
            for i,v in enumerate(vals):
                near(v,mean(stream[metric]['rms'][i] for stream in n['results'].values()))
    for key in l['mean']:
        for i in range(2):near(l['mean'][key][i],a['mean'][key][i])
        near(l['mean'][key][1],l['mean'][key][3])
    for tag in ('series','history'):
        for s,row in alt['full'][tag].items():
            assert len(row)==(2 if tag=='series' else 4)
            for k,x in alt['mean_'+tag][s].items():
                for i,v in enumerate(x):
                    near(v,mean(stream[k]['rms'][i] for stream in row.values()))
                    if i<3:near(v,tests['mean_'+tag][s][k][i])
    out={'steps':4*4096+tests['counts']['stream_steps']+tests['counts']['history_steps']}
    for group in ['mean_series','mean_history','long']:
        out[group]={}
        for record in ([tests,alt] if group!='long' else [l,a]):
            for i,method in enumerate(record['methods']):
                if method=='xgate':continue
                name='V3' if method=='v3' else method
                t=out[group].setdefault(name,{})
                if group=='long':
                    for metric,v in record['mean'].items():t[metric]=v[i]
                else:
                    for k,metrics in record[group].items():t[k]={metric:v[i] for metric,v in metrics.items()}
    (D/'evidence/cpu.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print('CPU controls passed',out['steps'])
def static():
    costs=load('evidence/cost')
    assert len(costs)==11
    for k,r in costs.items():
        for mode in ['base','perf']:
            for col in ['image_reads','image_writes','barriers']:
                assert r[mode][col]==costs['v3'][mode][col]
        if k not in ('v3','hybrid'):assert r['clean_checked'] and r['fault_checked']
    pins=load('evidence/installed')
    assert len(pins)==3 and all(len(files)==2 and all(v['equal'] for v in files.values()) for files in pins.values())
    print('Static counts and shader hashes passed')
def inspect():
    scores=load('evidence/scores')
    detail=load('evidence/detail')
    runs=load('evidence/runs')
    assert runs['total']==sum(n['frames_per_net']*2 for n in runs['series'])==43776
    assert all(t['base']!=t['alt'] and t['run']>0 for t in runs['series'])
    ages=load('evidence/ages')
    for k in ['walk','light','dark_light','dark_walk','fall','rise']:
        for m,v in ages[k].items():
            assert len(v)==6
            near(mean(v),scores[k][m]['first6']['mean'])
            near(v[0],scores[k][m]['first']['mean'])
    # A violation here disqualifies a candidate. This list is not a complete acceptance test.
    out={}
    for m in scores['light']:
        r=out[m]={}
        for s,methods in detail.items():
            assert len(methods)==11
            z=methods[m]
            assert z['dark']['count']+z['lit']['count']==373248
            near(z['all']['rgb'],z['N3'])
            if m in ('weave','agree','resolve'):
                assert z['N3']<methods['hybrid']['N3'] and z['dark']['rgb']<methods['hybrid']['dark']['rgb']
        for g,c in [('dark','trail'),('dark','fluct'),('dark_walk','first6'),('effects','near1'),('effects','near2'),('intact','trail'),('intact','fluct'),('light','first6'),('walk','temporal'),('pan','temporal'),('spill','rmse')]:
            n=scores[g][m][c]
            r[g+'.'+c]=[n['above_V3'],n['count']]
        if m!='V3':assert any(i>0 for i,j in r.values())
    (D/'evidence/exclusions.json').write_text(json.dumps(out,indent=1)+'\n')
    print('No candidate passes every condition')
if __name__=='__main__':
    static()
    if '--static' not in sys.argv:
        if (D/'light.json').exists() and (D/'advance.json').exists():cpu()
        else:
            captured=load('evidence/cpu')
            assert captured['steps']==19264 and len(captured['long'])==9
            print('Compact CPU tables only. Raw CPU replay requires repeat.sh or the experiment archive.')
    if len(sys.argv)==1:inspect()
