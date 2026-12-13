"""Independent path after freezing the hybrid screens. Run in a dedicated process."""
import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import scenes as s
import fallback

NAME='cross1440'


def setup():
    # Opposite signed reversal. New focal length, scene depths, actor and parallax.
    s.NEW=(*s.NEW,NAME)
    s.F=np.float32(1720)
    s.X=(np.arange(s.W,dtype='f')+.5-s.W/2)/s.F
    s.Y=(np.arange(s.H,dtype='f')[:,None]+.5-s.H/2)/s.F
    s.WORLD=(14.,3.9,8.6)
    s.YAW=(10.,7.25,2.5,2.5,7.75,11.25,11.25,6.5,4.75)
    s.actor=lambda t:np.float32(.74-.184*t)
    def pose(name,t):
        assert name==NAME
        angle=np.deg2rad(s.YAW[t])
        x=(0,0,0,0,0,0,.09,.21,.32)[t]
        z=(0,0,0,0,0,0,.05,.16,.24)[t]
        return np.float32(np.cos(angle)),np.float32(np.sin(angle)),np.float32(x),np.float32(z)
    s.pose=pose


def capture(folder):
    import run
    import build
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as path:
        tmp=Path(path)
        exe=build.build(tmp,portable=True)
        if run.run(exe,tmp,folder,'pan',False,['ffx64'])<=.75:
            raise RuntimeError('FFX64 control failed')
        run.run(exe,tmp,folder,NAME,True,['f5','ffx64'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--capture',action='store_true')
    parser.add_argument('--score',type=Path)
    args=parser.parse_args()
    setup()
    if args.capture: capture(args.folder.resolve())
    if args.score: fallback.run(NAME,args.folder,args.score)
