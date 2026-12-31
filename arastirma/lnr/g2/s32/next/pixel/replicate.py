"""Matched, pre-registered seed repeats."""
import advanced,ptrain,pbank,surfaces
from ptrain import WORK
def matched():
    for cfg in [*advanced.trials(),*surfaces.trials()]:
        if cfg['name'] in ('p07m','p12n'):
            for seed in (947,2027):
                yield dict(cfg,name=cfg['name']+'-'+str(seed),seed=seed)
if __name__=='__main__':
    with ptrain.exclusive():
        for cfg in matched():
            module=surfaces if cfg['domain']=='gallery' else advanced
            bank=surfaces.bank if module==surfaces else pbank.bank
            print(module.step(cfg,*bank()),flush=True)
