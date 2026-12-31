"""Extra open maps for the one-pass masked model. Does not alter D16."""
import sys
from stride.p17d3 import isolate
import masked
import stone

def run(label,kind):
    if label not in ('D37','D38'):raise ValueError('unknown diagnostic label')
    engine=isolate(masked.unified)
    engine.components=lambda cached=True:masked.components()
    model=masked.g.HERE/'models'/f'{label}.lnr'
    if kind=='stone':
        s=isolate(stone)
        s.unified=engine
        s.run(model,s.WORK/(label+'stone.json.gz'))
    elif kind in ('1080','1440'):
        engine.run(model,label,kind)
    else:raise ValueError('unknown test')
if __name__=='__main__':run(*sys.argv[1:])
