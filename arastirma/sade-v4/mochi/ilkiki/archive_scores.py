"""Compact CSV and SHA-256 receipts for the two immutable capture jobs.
Input path layout: ROOT/{small,silver}/{a,b}/... and ROOT/{small,silver}.json.
"""
from pathlib import Path
import json, hashlib, math, csv, argparse
import numpy as np
import analyze as a
import second


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def reduce_row(model,p,name,y):
    c=y['changes'][0]
    s=y['summary']
    row={'model':model,'power':p,'variant':name,
         'reference':'V3_noz' if name.endswith('_noz') else 'V3',
         'frame1_changes':c['first'],'frame2_changes':c['second'],
         'outside':c['outside'],'bare_changes':y['changes'][1]['total'],'max_step':c['peak']}
    row.update({'first2_'+k:v for k,v in y['first_two'].items()})
    for k in ('higher','lower','gain','loss'):
        row['first2_'+k]=sum(r['vs_v3'][k] for r in y['ages'][:2])
    for i,x in enumerate(y['ages'][:2],1):
        for k in ('trail','reverse'):
            row[f'frame{i}_{k}']=x[k]/x['n']
        row[f'frame{i}_mae']=x['absolute']/(3*x['n'])
        row[f'frame{i}_halo']=x['halo']
    for k in ('trail','reverse','mae','rgb_rms','chroma_rms','temporal_rms','halos',
              'new_colour','stable_colour','front_mae','behind_mae'):
        row['all_'+k]=s[k]
    for i,x in enumerate(y['steps'][:2],1):
        row[f'rms_{i}_{i+1}']=math.sqrt(x['movement']/(3*x['n']))
        row[f'worse_{i}_{i+1}']=x['vs_v3']['higher']
    for group in ('texture','boundaries'):
        for signal in ('rgb','colour'):
            v=y[group][signal]
            for k in ('added_new','added_lost','added_reversed','added_weaker'):
                row['_'.join((group,signal,k))]=v[k]
            if group=='boundaries':
                row['boundary_'+signal+'_sum']=v['mae_sum']
            else:
                row['edge_'+signal+'_rms']=v['edge_rms_event']
    for k in ('absolute','absolute_loss','absolute_loss5','movement','movement_loss','movement_loss5'):
        row['peak_'+k]=(y['peaks'][k] or {'value':0})['value']
    row['output_sha256']=c['output']
    return row


def split_materials(clips,model,power,table):
    """Per-band diagnostic. No 3x3 windows straddling different materials."""
    scoring=a.scoring
    saved=scoring.wall,scoring.STRIPE
    scoring.wall,scoring.STRIPE=second.wall,second.STRIPE
    try:
        planes=a.sequence(True)
        v3,bare=[clips['g'+power+s] for s in 'sb']
        for name in ('V3','guard','guard_flat'):
            image,_=a.method(name,planes,v3,None)
            assert hashlib.sha256(image.tobytes()).hexdigest()==table[name]['changes'][0]['output']
            totals=[]
            for label,lo,hi in [('dark',26,112),('fine',112,208),('check',208,295)]:
                row={'model':model,'power':power,'variant':name,'material':label}
                for age in (0,1):
                    t,y,x,_,_=scoring.geometry(8,age)
                    y=y[:,lo-scoring.TOP:hi-scoring.TOP,:]
                    target,base,ref=[f[t,y,x].astype(np.int32) for f in (image,v3,bare)]
                    e=target-ref
                    err=scoring.residual(e,second.STRIPE-second.wall(x,y))
                    a0=scoring.halo(target,ref)>10000
                    b0=scoring.halo(base,ref)>10000
                    delta=np.abs(e).sum(-1)-np.abs(base-ref).sum(-1)
                    scoring.add(row,**{k:err[k] for k in ('n','trail','reverse','absolute','chroma')},
                                halo=int(a0.sum()),new_halo=int((a0&~b0).sum()),
                                higher=int((delta>0).sum()),lower=int((delta<0).sum()))
                totals.append(row['absolute'])
                yield row|{'trail':row['trail']/row['n'],'reverse':row['reverse']/row['n'],
                           'mae':row['absolute']/(3*row['n'])}
            assert sum(totals)==sum(x['absolute'] for x in table[name]['ages'][:2])
    finally:
        scoring.wall,scoring.STRIPE=saved


def csv_write(out,rows):
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        for row in rows:
            w.writerow({k:format(v,'.10g') if isinstance(v,float) else v for k,v in row.items()})


def export(root,out,challenge):
    label='cool-2' if challenge else 'warm-1'
    rows,bands,receipt=[],[],{}
    for model in ('small','silver'):
        src=root/model
        scores=root/(model+'.json')
        doc=json.loads(scores.read_text())
        assert doc['scene']==label and doc['model']==model
        meta,clips=a.check_pair(src,6 if challenge else 14)
        assert doc['inputs']=={k:v['rgba_sha256'] for k,v in meta['blocks'].items()}
        assert digest(src/'host.json')==meta['build']
        assert all(doc['pins'][k]==meta[k] for k in doc['pins'])
        trials={}
        for sub in ('a','b'):
            rec=src/sub/'record.json'
            blocks=json.loads(rec.read_text())['blocks']
            trials[sub]={'record':digest(rec),'log':digest(src/sub/'run.log'),
                'frames':sum(len(b['measurements']) for b in blocks.values()),
                'calls':sum(x[1] for b in blocks.values() for x in b['measurements']),
                'dispatches':sum(x[2] for b in blocks.values() for x in b['measurements']),
                'history_reads':sum(b['measurements'][-1][3] for b in blocks.values())}
        receipt[model]={'scene':label,'trials':trials,'pins':doc['pins'],'env':meta['env'],
                        'inputs':doc['inputs'],'depth':{k:v['depth_sha256'] for k,v in meta['blocks'].items()},
                        'old_matches':doc['compared_to_existing'],'score_sha256':digest(scores)}
        for p,table in doc['results'].items():
            for name,y in table.items():
                assert y['changes'][0]['outside']==0 and y['changes'][1]['total']==0
                assert y['first_two']['n']==27976 and y['summary']['n']==58104
                assert all(x['vs_v3']['higher']==x['vs_v3']['lower']==0 for x in y['ages'][2:])
                rows.append(reduce_row(model,p,name,y))
            if challenge:
                bands.extend(split_materials(clips,model,p,table))
    out.mkdir(exist_ok=True,parents=True)
    csv_write(out/(label+'.csv'),rows)
    if bands:
        csv_write(out/'materials.csv',bands)
    (out/(label+'.json')).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(label,len(rows),'rows',len(bands),'material breakdowns')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--second',action='store_true')
    args=parser.parse_args()
    export(args.root,args.out,args.second)
