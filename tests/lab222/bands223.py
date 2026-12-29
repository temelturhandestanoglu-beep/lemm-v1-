"""Isolated pre-band experiment. Never changes files in the product tree."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
import model_side223 as base
from origin223 import once, sha, UP, W, H, REF

PLAN='a78941983bd7c8bbf6fb1d40f91a2465f484f43901cf9821604276e60c634d17'
MODEL=base.EVIDENCE.parent/'model'
HERE=Path(__file__).resolve().parent
LOCKED={}


def build(tmp):
    root=UP/'windows/shaders/renodx'
    out=tmp/'candidate'
    shutil.copytree(tmp/'spv',out)
    header=tmp/'look_common.hlsli'
    source=(root/header.name).read_text()
    algorithm=(HERE/'bands223.hlsli').read_text()
    marker='Edit ReadEdit(int2 pixel)'
    edited=once(source,marker,algorithm+'\n'+marker)
    edited=once(edited,'x.n = SrgbDecode(Neural.Load(int3(pixel, 0)).rgb);',
                'x.n = SrgbDecode(CleanEdit223(pixel));')
    meta={'algorithm':sha(algorithm.encode()),'base':sha(source.encode()),'original':{},'candidate':{}}
    for stage in ('band','compose'):
        name='look_'+stage
        wrapper=tmp/('vk_'+name+'.comp.slang')
        path=tmp/(name+'.cs_5_1.hlsl')
        shutil.copyfile(root/path.name,path)
        wrapper.write_text('#define RENODX_VULKAN 1\n#include "'+path.name+'"\n')
        spirv=out/('renodx_'+name+'.spv')
        for kind,code in [('original',source),('candidate',edited)]:
            header.write_text(code)
            subprocess.run(['slangc',wrapper,'-I',root,'-target','spirv','-profile','glsl_460',
                            '-entry','main','-stage','compute','-O2','-o',spirv],check=True)
            subprocess.run(['spirv-val','--target-env','vulkan1.3',spirv],check=True)
            meta[kind][stage]=sha(spirv.read_bytes())
        if meta['original'][stage]!=sha((tmp/'spv'/spirv.name).read_bytes()) or meta['candidate'][stage]==meta['original'][stage]:
            raise ValueError(('stale or incorrect build',stage,meta))
    print(meta,flush=True)
    return meta


def run(tmp,out,label):
    base.guard(MODEL/'ONKAYIT.md')
    if sha((MODEL/'BANT-PLAN.md').read_bytes())!=PLAN:
        raise ValueError('protocol')
    base.host(tmp)
    base.compile_renodx(tmp)
    trace=build(tmp)
    if label=='blind':
        if trace['candidate']!=LOCKED:
            raise ValueError('freeze both binaries before opening the new sequences')
        names,plans=blind(tmp,trace)
    elif label=='slope':
        names,plans=base.independent(tmp,trace)
    else:
        names,plans=base.development(tmp)
    for folder in ('released','trial'):
        base.render(tmp,folder,names,trace)
    if label!='blind':
        prior=json.loads((MODEL/('dev2.json' if label=='flat' else 'hold.json')).read_text())
        if trace['released']!=prior['released']:
            raise ValueError('reference capture mismatch')
    for name in names:
        if base.guide_hash(tmp/'released'/name)!=base.guide_hash(tmp/'trial'/name):
            raise ValueError('guide mismatch')
    trace.update(plan=PLAN, source=REF, tool=sha(Path(__file__).read_bytes()), repeats=2,
                 guidePairs=48*len(names), evaluator=sha(Path(base.__file__).read_bytes()),
                 inputs={n:sha(f.tobytes()) for n,f in names.items()},
                 networks={n:sha((tmp/(n+'.spv')).read_bytes()) for n in names})
    rows=base.compare(tmp,names,plans,trace,'trial')
    trace['groups']={}
    for kind in sorted(set(r['kind'] for r in rows)):
        group=[r for r in rows if r['kind']==kind]
        trace['groups'][kind]=dict(passed=sum(r['passed'] for r in group),total=len(group))
    trace['diagnostic']='rejected' if not all(r['passed'] for r in rows) else 'local thresholds only'
    base.write_table(out,label,rows,trace)
    print(label,trace['diagnostic'],trace['groups'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('split',choices=['flat','slope','blind'])
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK']='1'
    with tempfile.TemporaryDirectory() as scratch:
        run(Path(scratch).resolve(),args.output,args.split)
