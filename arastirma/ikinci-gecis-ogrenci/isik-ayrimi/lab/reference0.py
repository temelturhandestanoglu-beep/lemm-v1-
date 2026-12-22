"""Hold out an independent seed-zero run for both the fast control and Real 2.
Do not score Extrapolation using a first pass from either quality target.
"""
from generate import Masked, reference, save_private, SILVER, KEYS, scene, blocked
from pathlib import Path
import torch, cv2, sys, time

def main(shard):
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    blocked.install(64)
    net=Masked(Path('dlssnr.bin'))
    assert net.sha==SILVER
    for k in KEYS[shard::2]:
        for label in ('obj','empty','twin'):
            p=Path('lab/cache')/f'zero_{label}{k}.npz'
            if p.exists():continue
            print(time.strftime('%T'),k,label,flush=True)
            c=scene(k,empty=label=='empty',twin=label=='twin')
            a,b=reference(net,c,0)
            save_private(p,p1=a.astype('f2'),p2=b.astype('f2'))

if __name__=='__main__':main(int(sys.argv[1]))
