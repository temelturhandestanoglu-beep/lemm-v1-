"""Open diagnostic only. Force the direct branch solely in two CPU calls."""
from pathlib import Path
import sys,json,struct,subprocess,shutil,tempfile
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/'.work/lumen/force52'
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
from light52game import compare52 as base
from light32game.measure import sub
from game.proof import codes as rgb8
PIN='9ac4298cc5f25c8ea33a53c0a961046bd3c442d590ebe0fa54068d3fa5212d03'
FORCE=('r49','r52')


def observer(src):
    key='ratio=clamp(ratio,0.f,1.f);'
    log='std::cout.write(reinterpret_cast<const char*>(&ratio),sizeof(ratio));'
    flag='const bool forced=argc==5 && std::string(argv[4])=="force-one";'
    out=sub(src,key,flag+log+key+'if(forced)ratio=1.f;'+log)
    return sub(out,'if(argc==5){write(first);','if(argc==5&&!forced){write(first);')


def readings(home,models,x,fp,codes):
    result=base.readings(home,models,x,fp,codes)
    controls={}
    for name in FORCE:
        key=name+'_one'
        data=subprocess.check_output([home/'cpu51',models[name],'320','180','force-one'],
                                     input=x.tobytes(),timeout=45)
        before,gate=struct.unpack_from('<ff',data)
        if gate!=1. or before!=result['meters'][name][0]:
            raise ValueError('wrong forced gate')
        y=np.frombuffer(data,'<f4',offset=8).reshape(x.shape)
        if not np.isfinite(y).all() or y.min()<0 or y.max()>1:raise ValueError('invalid RGB')
        out=rgb8(y)
        codes[key]=out
        controls[key]=dict(raw=before,gate=gate,fp32=base.digest(y.tobytes()),
                rgb8=base.digest(out.tobytes()),effect=float(np.abs(y-x).mean(dtype=float)))
    result['forced_cpu_only']=controls
    return result


def bind(home):
    if base.digest(Path(base.__file__).read_bytes())!=PIN:raise ValueError('protocol')
    b=base.bind(home)
    (home/'plan.md').write_bytes((HERE/'plan.md').read_bytes())
    b.observer=observer
    b.readings=readings
    b.OFFLINE=[*b.OFFLINE,*(k+'_one' for k in FORCE)]
    b.identity.update(control_only=True,acceptance=False,forced_cpu=list(FORCE),
                      force_source=base.digest(Path(__file__).read_bytes()))
    return b


def run(path):
    from client import exclusive
    WORK.mkdir(parents=True,exist_ok=True)
    if path.parent.resolve()!=WORK.resolve() or path.exists():raise ValueError('new local file required')
    if shutil.disk_usage(WORK).free<140*1024**2:raise OSError('low space')
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=bind(home)
        b.build(home)
        print('built',flush=True)
        with exclusive(timeout=600):b.collect(home)
        b.analyse(home,path)
        if json.loads(path.read_bytes())['aggregate'] is None:raise ValueError('incomplete pairs')


if __name__=='__main__':run(Path(sys.argv[1]).absolute())
