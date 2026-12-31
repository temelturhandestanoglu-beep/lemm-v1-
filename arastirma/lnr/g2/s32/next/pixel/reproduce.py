"""Materialize training and development only. Run with PYTHONPATH from README."""
import argparse,json,torch
import ptrain,research,scene2,light32,train,pbank
from pnet import HERE,WORK
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('action',choices=['images','train','check'])
    ap.add_argument('name',nargs='?')
    a=ap.parse_args()
    torch.set_num_threads(1)
    if a.action=='images':
        for split in ('train','dev'):
            scene2.generate(split,train.RAY/split)
            light32.generate(split,train.LIGHT/split)
        return
    if a.action=='check':
        for file in (HERE/'models').glob('*.lnr'):
            if not research.complete(file.stem):raise ValueError(file.stem)
        return
    if not a.name:ap.error('need one registered job')
    with ptrain.exclusive():
        for module,bank,cfg in research.schedule():
            if cfg['name']!=a.name:continue
            ok=module.step(cfg,*bank())
            target=WORK/'runs'/a.name/'model.lnr'
            if pbank.tag(target)!=pbank.tag(HERE/'models'/(a.name+'.lnr')):raise ValueError('different model')
            print(json.dumps(dict(name=a.name,sha256=pbank.tag(target),trained_now=bool(ok))))
            return
    ap.error('for dynamic follow-ups use the recorded decision in research.py')
if __name__=='__main__':main()
