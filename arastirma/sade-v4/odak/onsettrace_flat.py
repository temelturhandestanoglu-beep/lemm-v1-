"""Freshgate'in düz duvarını aynı dondurulmuş çekirdeklerle gözle."""
from pathlib import Path
import os,sys,json,tempfile
import onsettrace_capture as c
from summary import sha,D,ROOT
from gaptrace import invoke,replace

CASES=('flat/walk30','flat/walk60')


def harness(fixture):
    # Resmî düz duvarın renkleri, hareket maskesi ve tersine dönüş sınamaları.
    base=c.harness()
    prefix=fixture[:fixture.index('int main(int argc,char**argv)')]
    main=base[base.index('int main(int argc,char**argv)'):]
    main=replace(main,'for(int s=0;s<3;s++)for(int e=walk30;e<=flash6;e++){','for(int s=3;s<=3;s++)for(int e=walk30;e<=walk60;e++){')
    main=replace(main,c.CONDITIONS,'')
    assert main.count(',moving());')==4
    main=main.replace(',moving());',',moving() && surface<3);')
    return '#include <fstream>\n'+prefix+main


def inputs():
    return {name:sha(D/name)for name in ('onsettrace_flat.py','../denge/fixture.py','../denge/reversal.inc')}


def run(root):
    meta=json.loads((root/'record.json').read_text())
    assert meta['inputs']==c.inputs()
    files=meta['generated']
    for k,h in files.items():assert sha(root/k)==h
    tmp=Path(tempfile.mkdtemp(dir=c.WORK))
    print(tmp,flush=True)
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke(sys.executable,'-B',D.parent/'denge/fixture.py',tmp)
    (tmp/'flat.cpp').write_text(harness((tmp/'after.cpp').read_text()))
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-I'+str(core),'-I'+str(root),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'flat.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'flat')
    invoke(tmp/'flat','--self-check')
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    results={}
    print('compiled',flush=True)
    for net in c.NETS:
        out=tmp/(net+'.bin')
        log=invoke(tmp/'flat',root/(net+'.spv'),root/'cedar',*[root/s for s in c.PAGES],out,env=env)
        (tmp/(net+'.txt')).write_text(log)
        assert [s[7:]for s in log.splitlines()if s.startswith('DEVICE ')]==[c.DEVICE]
        sizes={}
        for line in log.splitlines():
            if line.startswith('CASE '):
                _,surface,event,count=line.split()
                sizes[surface+'/'+event]=int(count)
        assert tuple(sizes)==CASES and out.stat().st_size==4*36*sum(sizes.values())
        results[net]=dict(sizes=sizes,raw_sha256=sha(out))
        print(net,sizes,flush=True)
    for k,h in files.items():assert sha(root/k)==h
    info=dict(inputs=inputs(),primary=sha(root/'record.json'),device=c.DEVICE,networks=results,
              frames=12*2*5*len(CASES)*len(c.NETS),generated={k:sha(tmp/k)for k in ('flat.cpp','after.cpp','reversal.inc')})
    (tmp/'record.json').write_text(json.dumps(info,indent=1))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    run(Path(sys.argv[1]).resolve())
