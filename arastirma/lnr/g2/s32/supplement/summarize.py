"""Recreate paired tables from anonymous per-family metrics only."""
import gzip,json,os,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'s32'),str(root)]
import score32 as s
from identity import EV,atomic,read,sha,candidate,encode

def summarize(file,name):
    data=json.loads(gzip.decompress(file.read_bytes()))
    raw=s.report(data,name)
    summary={}
    for domain,r in raw.items():
        scores=data['scores'][domain]
        means={m:s.stats({i:row[m]['mae'] for i,row in scores.items()}) for m in next(iter(scores.values()))}
        failures={k:[v['metric'] for v in vals if v['protection']=='KALDI'] for k,vals in r['regressions'].items()}
        gaps={k:[v['metric'] for v in vals if v['missing']] for k,vals in r['regressions'].items()}
        summary[domain]=dict(absolute=means,comparisons=r['controls'],failed=failures,unsupported=gaps)
    return dict(model=candidate(name)[0]['sha256'],scope=data['split'],input=sha(file),domains=summary),raw

if __name__=='__main__':
    dest=root/'.work/s32/tables'
    dest.mkdir(exist_ok=True,parents=True)
    for split in ['development','blind']:
        table,full=summarize(EV/(split+'.json.gz'),'g32')
        atomic(dest/(split+'.json'),table)
        (dest/(split+'-metrics.json.gz')).write_bytes(gzip.compress(encode(full),mtime=0))
        for k,v in table['domains'].items():
            print(split,k,{m:round(r['mean'],7) for m,r in v['absolute'].items()})
            print('raw',v['comparisons']['raw'],'refit',v['comparisons']['refit'])
