"""Re-score delayed openings on the original geometry, keeping both clocks."""
import argparse
import filecmp
from pathlib import Path
import sys
import offset as o
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import cohorts as c

JOBS=[['v3','3','stripe','orig'],['spar','3','stripe','candidate'],
      ['v3','3','bare','oldbare'],['spar','3','bare','newbare']]

def trim(pair):
    o.check(len(pair)==2 and all(z.shape==(9,320,320,3) for z in pair),'expected a 9 frame pair')
    return tuple(z[1:] for z in pair)

def consistent(first,second):
    def omit(record):
        return {label:{k:v for k,v in block.items() if k!='block_sha256'}
                for label,block in record['blocks'].items()}
    o.check(omit(first)==omit(second),'non-identical replay')

def compare(lab,model):
    labels=['shift'+model+t for t in ('a','b')]
    rec=[o.run(lab,name,model,JOBS) for name in labels]
    consistent(*rec)
    data={}
    for method,trial,ctrl in (('v3','orig','oldbare'),('spar','candidate','newbare')):
        values=[]
        for key in (trial,ctrl):
            files=[lab/'offset41'/name/(key+'.rgba') for name in labels]
            o.check(filecmp.cmp(*files,shallow=False),'different buffers')
            rgba,meta=c.s.read_rgba(files[0])
            o.check(meta['sha256']==rec[0]['blocks'][key]['rgba_sha256'],'input moved')
            values.append(rgba)
        data[method]=trim(values)
    split={key:c.split(pair) for key,pair in data.items()}
    analysis={key:c.s.analyse(pair,data['v3']) for key,pair in data.items()}
    old=c.run(model)
    o.check(old==o.g.load(D.parent/(model+'-cohorts.json')),'original timing mismatch')
    result=dict(model=model,recordings=rec,methods=analysis,by_open=split,
                original=old['comparison'],delayed=c.compare(split['v3'],split['spar']),
                original_inputs=old['inputs'],physical_frame_shift=1,script=o.b.sha(Path(__file__)))
    o.w.save(D/(model+'-reopen.json'),result)
    print(model,'first opening trail',result['delayed'][0]['trail'])
    print(model,'following step',result['delayed'][1]['temporal_rms'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=o.g.MODELS)
    arg=p.parse_args()
    compare(arg.lab.resolve(),arg.model)
