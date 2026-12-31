"""Replay the fitted variants with one corrected geometry attachment, isolated from D16."""
import sys
import gmnet as g
from stride.p17d3 import isolate
import masked,validate_extra

def run(name,full=False):
    if name not in ('D37','D38','D39','D40','D41','D42'):raise ValueError('unexpected weight')
    model=g.WORK/'runs'/name/'model.lnr'
    if not model.exists():model=g.HERE/'models'/f'{name}.lnr'
    engine=isolate(masked.unified)
    engine.components=lambda cached=True:masked.components()
    probe=isolate(validate_extra)
    probe.engine=engine
    row=probe.run(name)
    if full:
        path=engine.WORK/f'{name}paired.json.gz'
        if not path.exists():engine.run(model,name,'paired')
        from check_game import read
        receipt=read(path)
        if (receipt['package']!=row['package'] or receipt['files']!=row['files'] or
                not receipt['tracks_complete']):raise ValueError('different full replay')
        return receipt
    return row

if __name__=='__main__':run(sys.argv[1],len(sys.argv)>2 and sys.argv[2]=='full')
