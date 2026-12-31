"""P00. Reuse the immutable R52 diagnostic, in an isolated transient directory."""
from pathlib import Path
import hashlib,json,sys,shutil,tempfile
from light52game import compare52 as prev
from client import exclusive

WORK=prev.ROOT/'.work/pixel/screen'
PIN='9ac4298cc5f25c8ea33a53c0a961046bd3c442d590ebe0fa54068d3fa5212d03'


def run(out):
    out=Path(out).absolute()
    WORK.mkdir(parents=True,exist_ok=True)
    if out.parent.resolve()!=WORK.resolve() or out.exists() or out.is_symlink():
        raise ValueError("new local record required")
    if hashlib.sha256(Path(prev.__file__).read_bytes()).hexdigest()!=PIN:raise ValueError("protocol")
    if shutil.disk_usage(WORK).free<100*1024**2:raise OSError("low space")
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=prev.bind(home)
        b.build(home)
        print('P00 built',flush=True)
        with exclusive(timeout=480):b.collect(home)
        b.analyse(home,out)
        if json.loads(out.read_bytes())['aggregate'] is None:raise ValueError("not paired")


if __name__=='__main__':run(sys.argv[1])
