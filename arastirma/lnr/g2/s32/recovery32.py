"""Recover without borrowing the original optimizer, a game installation or reference data."""
from pathlib import Path
import os,tempfile
from identity import read,sha,atomic,candidate,WORK,EV,ROOT
import package32 as pkg

def data_home():
    # The earlier experimental cache can be imported by digest, never required.
    local=WORK/'dataset'
    import learn32
    old=ROOT/'.work/s32-probe/light/data'
    if old.is_dir() and not local.exists():
        for split in ('train','dev'):learn32.paths(old,split)
        return old
    return local

def prepare(root):
    import light32,learn32
    for split in ('train','dev'):
        light32.generate(split,root/split)
        learn32.paths(root,split)

def interrupt(root):
    import learn32 as l,opponent32 as o,torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    prepare(root)
    data,dev=(l.load_data(l.paths(root,k)[:2]) for k in ('train','dev'))
    trials={}
    for name,fn in [('l32',l.fit),('g32',o.run)]:
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            trial=Path(d)
            expected=fn(root,trial/'a',name,391,data,dev,steps=7)
            pause=fn(root,trial/'b',name,391,data,dev,steps=7,stop=3)
            restored=fn(root,trial/'b',name,391,data,dev,steps=7)
            for k in ('config','order','final','changes','max_grad','curve'):
                if expected[k]!=restored[k]:raise ValueError('resume mismatch '+k)
            folder=trial/'b'/f'{name}-391'
            ck=l.verify_checkpoint(folder,restored['config'])
            if len(ck['sequence'])!=7 or pause!={'paused':3}:raise ValueError('interruption')
            meta=read(folder/'checkpoint.json')
            atomic(folder/'checkpoint.json',dict(meta,sha='0'*64))
            try:l.verify_checkpoint(folder,restored['config'])
            except ValueError:pass
            else:raise ValueError('accepted invalid checkpoint')
            trials[name]=dict(paused=3,steps=7,order=restored['order'],final=restored['final'],
                continuous=expected['final'],bad_checkpoint='rejected',scope='two training and two dev sequences')
    return trials

def train(name,seed,root):
    import learn32 as l,opponent32 as o
    prepare(root)
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data,dev=(l.load_data(l.paths(root,k)) for k in ('train','dev'))
    if name in o.NAMES:
        row=o.run(root,WORK/'opponent',name,seed,data,dev)
    elif name in l.NAMES:
        if name in ('student8','pruned'):l.fit(root,WORK/'fit','p32',seed,data,dev)
        row=l.fit(root,WORK/'fit',name,seed,data,dev)
    else:raise ValueError('not a training recipe')
    if seed==391 and row['final']!=candidate(name)[0]['sha256']:raise ValueError('export not identical')
    return row
