"""Capture the two fixed software networks in separate processes, one thread each."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os,sys
import blind26run as h
from blind26run import require,R,NETS

PIN='b9baf236c1c36afa062e877d81bd48afe112b91d259bc05c5b4110319120cad4'


def run(tmp,prepared_pin):
    tmp=tmp.resolve()
    cfg=h.inspect(tmp,prepared_pin)
    require(cfg['manifest_sha256']==PIN,'unapproved method list')
    names=[m['name']for m in cfg['methods']]
    require(names==['V3','aspen','plum','variance','bridge','witness','echo'],'order')
    require(not any((tmp/(k+s)).exists()for k in NETS for s in ('.bin','.txt'))
            and not (tmp/'record.json').exists(),'expected clean prepared fixture')
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    def invoke(net):
        out=R.invoke(tmp/'surface',tmp/(net+'.spv'),*[tmp/'methods'/n for n in names],
                     tmp/(net+'.bin'),env=env)
        with (tmp/(net+'.txt')).open('x')as f:f.write(out)
        values=h.files(tmp,net,cfg)
        require(h.inspect(tmp,prepared_pin)==cfg,'change during capture')
        print(net,values['trace'],flush=True)
        return values
    with ThreadPoolExecutor(max_workers=2)as pool:
        outputs=dict(zip(NETS,pool.map(invoke,NETS),strict=True))
    record=dict(**cfg,prepared_sha256=prepared_pin,files=outputs)
    pin=R.write(tmp/'record.json',record)
    require(h.verify_capture(tmp,prepared_pin)==pin,'postvalidation')
    return pin


if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('run_dir SHA-256')
    print(run(Path(sys.argv[1]),sys.argv[2]))
