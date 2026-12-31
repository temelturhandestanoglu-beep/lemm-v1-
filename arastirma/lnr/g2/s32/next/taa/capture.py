"""Two isolated local route 6 captures. Never uses an existing display."""
import argparse
import contextlib
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace

import client
import radiance

HOME=radiance.WORK/"taa"/"work"
MODEL=radiance.HERE/"models"/"r17.lnr"
PIN="db229ea04f367f0a36c6ace9084771f88ab2f4969d32c4a533a33a46c42d2684"
LEVELS=("easy","fence")


@contextlib.contextmanager
def lock(wait):
    deadline=time.monotonic()+wait
    while True:
        with contextlib.ExitStack() as stack:
            try:
                stack.enter_context(client.exclusive())
            except BlockingIOError:
                if time.monotonic()>=deadline:
                    raise
                time.sleep(1)
                continue
            yield
            return


def run(level,wait=120):
    if level not in LEVELS or client.sha(MODEL)!=PIN:
        raise ValueError("wrong level or model")
    root=client.g.private(HOME)
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    session=[]
    def allocate(*,dir,prefix):
        if dir!=radiance.WORK or prefix!="play-" or session:
            raise ValueError("unexpected allocation")
        p=tempfile.mkdtemp(dir=root,prefix=level+"-")
        session.append(Path(p))
        return p
    with lock(wait):
        client.audit(MODEL)
        # Preserve the SDK, binary, display creation, and global exclusion lock.
        # Restrict this process's client.run output directory to own private tree.
        original=client.tempfile
        try:
            client.tempfile=SimpleNamespace(mkdtemp=allocate)
            result=client.run(MODEL,level,route=6,seconds=1,minimum=165)
        finally:
            client.tempfile=original
        if result["evaluated"]!=PIN or result["run"]["level"]!="map-easy/"+level:
            raise ValueError("identity")
    return session[0]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("levels",nargs="+",choices=LEVELS)
    args=parser.parse_args()
    os.umask(0o077)
    for key in args.levels:
        print("saved",run(key).name,flush=True)
