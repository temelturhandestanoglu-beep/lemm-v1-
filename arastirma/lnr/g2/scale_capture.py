"""Fresh paired 1080p training and development acquisition. No exam access."""
import shutil
import game_target
import game_deps as g
import installer
from resolution import acquire


def run(folder):
    folder=g.private(folder)
    if shutil.disk_usage(g.WORK).free<7*2**30:raise OSError('insufficient space')
    folder.mkdir(exist_ok=False)
    train=game_target.TRAIN[::2]
    dev=game_target.LEVELS
    assert len(set(train+dev))==16
    with installer.locked(False):
        installer.audit()
        with g.display(g.env(g.ROOT,folder/'server'),folder/'xvfb',2144,1224) as display:
            for split,levels in [('train',train),('dev',dev)]:
                for i,level in enumerate(levels):
                    r=acquire(folder/split/f'L{i}',display,level,1920,1080)
                    print(split,i,level,r['valid'],flush=True)
                    if not r['valid']:raise ValueError(level)


if __name__=='__main__':
    import sys
    run(sys.argv[1])
