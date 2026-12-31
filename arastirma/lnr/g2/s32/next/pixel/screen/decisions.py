"""Paired diagnostics. Each method is compared within a frame and within a route."""
import argparse,json,gzip
from pathlib import Path
import numpy as np
from . import analyse,acquire as a


def mean(values):
    return float(np.mean(list(values)))


def levels(d):
    analyse.validate(d)
    out={}
    for mode in ('single','normal'):
        rows=[r for r in d['rows'] if r['lighting']==mode and r['level'] in a.STANDARD]
        dest=out[mode]={}
        def stats(rs):
            def gain(key,target='T',live='Y'):
                return mean(r['metrics'][key+'_'+target]-r['metrics'][live+'_'+target] for r in rs)
            score={'total_'+k:gain(k) for k in ('X','r42','r50','r52','mean','s32','g32','F')}
            score.update(gradient_X=gain('X','edge_gradient'),texture_X=gain('X','texture'),
                chroma_X=gain('X','chroma'),sampling_X=gain('X','L'),
                decision_T=gain('mean',live='cpu'),decision_L=gain('mean','L','cpu'),
                decision_wins=sum(r['metrics']['cpu_T']<r['metrics']['mean_T'] for r in rs),
                n=len(rs),changed=mean(r['mean_intervention']['changed_cpu_rgb8'] for r in rs),
                same_r52=mean(r['same_as_Y']['r52'] for r in rs),
                good=mean(r['effect_T']['mean']['better'] for r in rs),
                bad=mean(r['effect_T']['mean']['worse'] for r in rs),
                live_vs_cpu=mean(abs(r['metrics']['cpu_T']-r['metrics']['Y_T']) for r in rs))
            return score
        for key in a.STANDARD:
            dest[key]=stats([r for r in rows if r['level']==key])
        dest['all']=stats(rows)
    return out


def read(path):
    return levels(json.loads(gzip.decompress(path.read_bytes())))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('report',type=Path)
    print(json.dumps(read(p.parse_args().report),indent=1,allow_nan=False))
