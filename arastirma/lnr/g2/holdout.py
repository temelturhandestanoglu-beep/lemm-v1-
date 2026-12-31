"""Independent gates for the physical target and the 2x game redraw."""
from pathlib import Path
import hashlib,json,subprocess
import torch
import numpy as np
import spatial,fast,game_target,fit2
from game.proof import codes, floats
import evaluate2 as ev
ROOT=Path(__file__).resolve().parent
LEVELS=('map-vidski/4way','map-paxed/01_fastpenta','map-hard/check','map-slippi/04_choice',
        'map-tones/blue','map-fwp/adventure','map-ckk/02','map-mym/circuit2')

def verify():
    path=ROOT/'evidence/exam-lock.json'
    lock=ev.load(path)
    if not lock['files'] or lock['levels']!=list(LEVELS) or set(LEVELS)&set(game_target.TRAIN+game_target.LEVELS):
        raise ValueError('incorrect partition')
    for name,digest in lock['files'].items():
        if ev.scene2.sha(ROOT/name)!=digest:raise ValueError('changed '+name)
    if (ROOT.parents[2]/'.git').exists() and subprocess.check_output(
         ['git','show','HEAD:./evidence/exam-lock.json'],cwd=ROOT)!=path.read_bytes():
        raise ValueError('uncommitted lock')
    return lock

def capture(folder,binary):
    lock=verify()
    return game_target.acquire(folder,binary,ROOT/lock['game_model'],LEVELS)

def game_controls():
    c=game_target.controls(ev.MODELS)
    def wrap(net):
        return lambda x:spatial.predict(net,x)
    torch.manual_seed(391)
    c['F_random']=wrap(fast.Fast())
    c['F_float']=wrap(fast.decode((ev.MODELS/'fast.g2').read_bytes()))
    c['F_RGB8']=lambda x:floats(codes(c['F_float'](x)))
    c['bypass']=lambda x:x.copy()
    for name in ('pixel','refit'):
        m=fit2.make(name)
        m.load_state_dict({k:torch.from_numpy(a) for k,a in fit2.npz(ev.MODELS/f'game-{name}.npz').items()})
        c['game_'+name]=wrap(m.eval())
    mx=np.array(ev.load(ev.EV/'game-train.json')['color'])
    c['game_color']=lambda x:(x@mx[:3]+mx[3]).clip(0,1).astype('f')
    return c

def score(folder,out,levels=LEVELS):
    if levels==LEVELS:verify()
    torch.set_num_threads(1)
    controls=game_controls()
    table=game_target.aggregate({level:folder/f'L{i}' for i,level in enumerate(levels)},controls)
    if table['valid']:
        chosen='live' if levels==LEVELS else 'F_RGB8'
        paired={}
        for candidate in table['mean']:
            stats={}
            for metric in table['mean'][chosen]:
                vals={name:row[candidate][metric]-row[chosen][metric] for name,row in table['per_level'].items()
                      if row[chosen][metric] is not None and row[candidate][metric] is not None}
                if not vals:continue
                diff=np.array(list(vals.values()))
                ci=np.percentile(np.random.default_rng(2027).choice(diff,(4000,len(diff))).mean(1),[2.5,97.5])
                stats[metric]=dict(n=len(vals),worst=min(vals,key=vals.get),delta=vals,ci=ci.tolist(),
                        no_regression=bool(len(vals)>=8 and min(min(diff),ci[0])>=-.001))
            paired[candidate]=stats
        table['paired_vs_selected']=paired
        table['evaluated']=chosen
        for i,case in enumerate(table['levels'].values()):
            for frame in case:
                if levels==LEVELS:
                    key=str(frame['frame'])
                    folder_i=folder/f'L{i}'
                    rgb=lambda suffix:np.fromfile(folder_i/(key+suffix+'.rgba'),'u1').reshape(-1,frame['size'][0],4)[::-1,:,:3]
                    x,y=rgb('X'),rgb('Y')
                    frame['expected_max']=int(abs(codes(controls['F_float'](floats(x[None])))[0].astype('i')-y).max())
                    if frame['expected_max']>1 or 'presented' not in frame['rgb8_max']:
                        table['valid']=False
    ev.save(out,table)
    return table
