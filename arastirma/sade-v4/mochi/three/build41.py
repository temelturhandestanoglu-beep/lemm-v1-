"""Generate a 3.00-only display estimate on Spar's network/history ABI."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
FAST=HERE.parents[3]/'third_party/mochizuki/windows/shaders/renodx-fast'
BASE='9c496366f1591ba1f6b13e0fbe47ac8db9ddce1ad6e28adb71a8b6c5af64a803'
FIT='d71970973a732cffd59605cc633b887f079e6f4bc062f44f4493e54fdf224de0'
MODES={'pergel':'stable','simetri':'average'}
PAIR=('renodx_il_sade.spv','renodx_il_sade_ga.spv')
LAYER="""vec3 project41(vec3 v,float level,float rich,vec4 luma,vec4 colour){
    precise float avg=((v.r+v.g)+v.b)/3.;
    precise float norm=inversesqrt(1.+(255.*255./192.)*dot(v,v));
    precise vec4 h=vec4(1.,level,rich,norm);
    return vec3(avg*dot(luma,h))+(v-vec3(avg))*dot(colour,h);
}
vec3 v4_picture(vec3 x,vec3 p,vec3 q){
    precise vec3 base=clamp(q,0.,1.);
    precise float mu=((x.r+x.g)+x.b)/3.;
    precise vec3 dx=x-vec3(mu);
    precise float sat=dot(dx,dx);
    precise float rich=sat/(sat+.005);
    precise float level=2.*mu-1.;
    precise vec3 step41=project41(.5*(base-x),level,rich,@L0@,@C0@);
@EVEN@
    precise vec3 room=mix(base,1.-base,greaterThan(step41,vec3(0.)));
    precise vec3 u=room*inversesqrt(max(room*room+step41*step41,vec3(1.e-20)));
    return base+step41*u;
}
"""

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def require(c,m):
    if not c:raise ValueError(m)

def source(parent,mode):
    require(sha(parent)==BASE and sha(HERE/'fit.json')==FIT,'wrong source or fit')
    old=parent.read_text()
    i=old.index('vec3 v4_picture(')
    j=old.index('// END_PICTURE',i)
    lam=json.loads((HERE/'fit.json').read_text())['coefficients'][MODES[mode]]
    even='''    precise vec3 pivot=clamp(p,0.,1.);
    step41+=project41(.5*(base+x)-pivot,level,rich,@L1@,@C1@);'''
    core=LAYER.replace('@EVEN@',even if any(lam[8:]) else '')
    for idx,k in enumerate(('L0','C0','L1','C1')):
        core=core.replace('@'+k+'@','vec4('+','.join(f'{u:.9f}' for u in lam[4*idx:4*idx+4])+')')
    require('@' not in core,'unresolved parameter')
    return old[:i]+core+old[j:]

def run(parent,out,verify):
    tools={k:Path(shutil.which(k)).resolve() for k in ('glslangValidator','spirv-val','spirv-dis')}
    data={'base':BASE,'fit':FIT,'script':sha(Path(__file__)),'tools':{k:sha(v) for k,v in tools.items()},'modes':{}}
    require(not out.resolve().is_relative_to(HERE.parents[3]),'external output required')
    out.mkdir(exist_ok=verify,parents=True)
    for tag in (*MODES,'spar'):
        with tempfile.TemporaryDirectory(dir=out) as t:
            root=Path(t)
            code=root/'v.comp'
            code.write_text(source(parent,tag) if tag!='spar' else parent.read_text())
            stats={}
            for name,extra in zip(PAIR,([],['-DNR_STYLE_GRADE_CLOSED']),strict=True):
                path=root/name
                subprocess.run([tools['glslangValidator'],'-V','--target-env','vulkan1.3','-DLEMMY_SADE',
                                *extra,'-I'+str(FAST),code,'-o',path],check=True,stdout=subprocess.PIPE)
                subprocess.run([tools['spirv-val'],'--target-env','vulkan1.3',path],check=True)
                asm=subprocess.check_output([tools['spirv-dis'],path],text=True)
                stats[name]={key:asm.count(' '+key+' ') for key in ('OpImageRead','OpImageWrite','OpImageFetch','OpControlBarrier','OpFAdd','OpFMul','OpFDiv','OpDot')}
                if tag=='spar':require(sha(path)==sha(parent.parent/name),'compiler mismatch')
            hashes={f.name:sha(f) for f in root.iterdir()}
            data['modes'][tag]={'hash':hashes,'static':stats}
            if tag!='spar':
                if verify: require(hashes=={f.name:sha(f) for f in (out/tag).iterdir()},'changed output')
                else:shutil.copytree(root,out/tag)
    target=HERE/'build.json'
    if verify:require(json.loads(target.read_text())==data,'changed build')
    else:
        with target.open('x') as f:f.write(json.dumps(data,sort_keys=True,indent=2)+'\n')
    for k,d in data['modes'].items():print(k,d['static'][PAIR[0]])

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'--verify' in sys.argv)
