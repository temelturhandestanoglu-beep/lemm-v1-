"""Strictly two processes, one for each fixed backend and a single frozen candidate."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys
import os
from summary import D,sha,read
import lanternrun27 as h
from lanternrun27 import require,R


def verify_list(plan,rows,pin):
    require(pin==plan['manifest'],'frozen list hash')
    require(len(plan['rank'])==12 and plan['name']==min(plan['rank'],key=plan['rank'].get),'selection')
    require([r['name'] for r in rows]==['V3','aspen','plum','variance','bridge','witness','echo',plan['name']],'frozen order')


def selected():
    sel,methods=read('selection27'),read('lantern27_method')
    for name,pin in sel['sources'].items():R.verify(D/name,pin)
    path=D/'evidence/lantern27_method.json'
    verify_list(sel,methods,sha(path))
    require(h.checked_manifest(path,sel['manifest'])==methods,'content')
    return path,sel['manifest'],methods


def capture(out,pre):
    path,pin,methods=selected()
    cfg=h.inspect(out,pre)
    require(cfg['manifest_sha256']==pin and cfg['methods']==methods,'wrong staged method')
    require(not any((out/(net+s)).exists()for net in h.NETS for s in ('.bin','.txt'))
            and not (out/'record.json').exists(),'already used')
    paths=[out/'methods'/m['name']for m in methods]
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    def measure(net):
        log=R.invoke(out/'surface',out/(net+'.spv'),*paths,out/(net+'.bin'),env=env)
        with (out/(net+'.txt')).open('x')as f:f.write(log)
        result=h.files(out,net,cfg)
        require(h.inspect(out,pre)==cfg,'capture drift')
        print(net,result['trace'],flush=True)
        return result
    with ThreadPoolExecutor(max_workers=2)as pool:
        files=dict(zip(h.NETS,pool.map(measure,h.NETS),strict=True))
    record=R.write(out/'record.json',dict(**cfg,prepared_sha256=pre,files=files))
    require(record==h.verify_capture(out,pre),'record')
    return record


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    mode,folder,param=sys.argv[1:]
    out=Path(folder).resolve()
    if mode=='prepare':
        path,pin,_=selected()
        print(h.prepare(Path(param),path,pin,out))
    elif mode=='run':
        print(capture(out,param))
    else:raise ValueError(mode)
