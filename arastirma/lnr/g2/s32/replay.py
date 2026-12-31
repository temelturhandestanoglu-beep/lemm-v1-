"""Verify and retrain the original S32 separately, without writing to A1 or G2 sources."""
from pathlib import Path
import torch,json
import fit2,spatial,scene2
ROOT=Path(__file__).resolve().parents[1]
def replay(data,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if not (data/'train/manifest.json').exists():
        for split in ('train','dev'):scene2.generate(split,data/split)
    identity=spatial.sha(b''.join((data/k/'manifest.json').read_bytes() for k in ('train','dev')))
    expected=json.loads((ROOT/'evidence/training.json').read_bytes())['s32-391']
    if identity!=expected['data_id']:raise ValueError('different dataset')
    fn=ROOT/'.work/study/s32-391/last.pt'
    if not fn.exists():fn=out/'last.pt'
    result=fit2.train(fit2.dataset(data,'train'),fit2.dataset(data,'dev'),'s32',391,out,identity)
    for k in ('initial','best','last','steps','chosen','dev','data_id'):
        if result[k]!=expected[k]:raise ValueError(k)
    if fn.parent!=out and spatial.sha(fn.read_bytes())!=expected['checkpoint']:raise ValueError('checkpoint')
    a,b=[torch.load(p,map_location='cpu',weights_only=True) for p in [fn,out/'last.pt']]
    def same(x,y):
        if isinstance(x,torch.Tensor):return torch.equal(x,y)
        if isinstance(x,dict):return x.keys()==y.keys() and all(same(x[k],y[k]) for k in x)
        return x==y
    for key in ('cfg','model','opt','rng','torch','best_state','step'):
        if not same(a[key],b[key]):raise ValueError('changed '+key)
    result['stored_checkpoint']=fn.parent!=out
    result['verified_states']=['model','best_state','opt','rng','torch','step']
    return result
if __name__=='__main__':
    import sys,game_deps as g
    print(json.dumps(replay(*[g.private(p) for p in sys.argv[1:]]),indent=2))
