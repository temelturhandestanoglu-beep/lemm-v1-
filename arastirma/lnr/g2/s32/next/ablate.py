"""Hold input order or arm width constant when comparing transport errors."""
import retrain
from train import record
from radiance import WORK

RECIPES={
    'local':dict(local=True),
    'untied':dict(trace=0.),
    'stable':dict(trace=6.),
    'balance':dict(trace=2.,weights=(320,1152,160,32,128,768)),
    'heavy':dict(trace=4.,weights=(448,2048,160,32,160,832)),
}
if __name__=='__main__':
    b=retrain.cache()
    for tag,args in RECIPES.items():
        retrain.fit(b,5,tag=tag,**args)
