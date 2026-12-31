"""Reuse the frozen six-frame R17 protocol with a newly pinned LNG3 model."""
import tempfile,sys,importlib,json,shutil
from pathlib import Path
import radiance as r
from identity import sha,atomic
from taa import capture
from game import proof
import client

def run(model,out):
    if out.exists() or model.parent!=r.HERE/'models' or not model.stem.isalnum():
        raise ValueError('new output and research weights required')
    r.load(model)
    label=model.stem
    with tempfile.TemporaryDirectory(dir=r.WORK) as temp:
        parent=Path(temp)
        folder=parent/'bound'
        folder.mkdir()
        # Replicate historical labels consistently in hash checks and metric names.
        for name in ('__init__','alpha_probe','capture','inspect_alpha','route6'):
            text=(r.HERE/'taa'/(name+'.py')).read_text().replace(capture.PIN,sha(model))
            text=text.replace('r17',label).replace('R17',label.upper())
            (folder/(name+'.py')).write_text(text)
        sys.path.insert(0,str(parent))
        try:
            a=importlib.import_module('bound.alpha_probe')
            checks=importlib.import_module('bound.inspect_alpha')
        finally:
            sys.path.pop(0)
        if a.cap.PIN!=sha(model) or a.cap.MODEL!=model:raise ValueError('candidate')
        a.ROOT=parent/'build'
        a.build()
        shutil.copyfile(model,a.ROOT/'weights.lnr')
        for level in a.cap.LEVELS:
            a.acquire(level)
        data=checks.report(a.cap.LEVELS)
        methods,ids,net=checks.r.controls()
        rows=[]
        for level,v in data['groups'].items():
            for f in v['frames']:
                row=checks.r.measure(a.ROOT/level/'run',f,a.ROOT,methods,net,True)
                rows.append(row)
        data['complete'] &= len(rows)==6 and all(f['valid'] for f in rows)
        data.update(control_ids=ids,mean=checks.r.average([v['scores'] for v in rows]),
                    source=sha(__file__),gates=[v['gate'] for v in rows])
        atomic(out,data)
        print(data['complete'],data['gates'],{k:data['mean'][k]['mae'] for k in ('X','F','s32','g32','live')})
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
