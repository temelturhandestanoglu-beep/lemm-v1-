"""Standalone Vulkan/CPU checks. The game uses GL, never this queue."""
import json,os,subprocess as sp,tempfile,shutil
from pathlib import Path
import numpy as np
import torch
from game.proof import codes,floats
import native,deploy
import radiance as r
from train import record,digest

def compute(m):
    n=m.w//4
    shader=(r.ROOT/'runtime/vk/gate.comp').read_text().split('vec3 times(')[0]
    shader+='''
vec3 tap(ivec2 q){
    q=clamp(q,ivec2(0),ivec2(p.w-1,p.h-1));
    int i=3*(q.y*p.w+q.x);return vec3(x[i],x[i+1],x[i+2]);
}
void saveLayers(vec4 a[%d],vec4 b[%d]){
    if(p.stage==6){
        int start=(int(gl_GlobalInvocationID.y)*p.w+int(gl_GlobalInvocationID.x))*p.channels;
        for(int k=0;k<p.channels;++k){
            feature[start+k]=a[k/4][k%%4];
            strength[start+k]=b[k/4][k%%4];
        }
    }
}
'''%(n,n)
    shader+=deploy.fragment(m,True)
    shader+='''
void main(){
    ivec2 q=ivec2(gl_GlobalInvocationID.xy);
    if(q.x>=p.w||q.y>=p.rows)return;
    q.y+=p.first;
    int i=3*(q.y*p.w+q.x);
    vec3 center=tap(q),v=response(q,center);
    for(int c=0;c<3;++c){
        if(p.stage==6)delta[i+c]=v[c];
        y[i+c]=clamp(center[c]+v[c],0.,1.);
    }
}
'''
    if m.version in (13,14):
        shader=shader.replace('readonly buffer Model','buffer Model')
        shader=shader.replace('    ivec2 q=ivec2(gl_GlobalInvocationID.xy);',
             '    if(p.stage==7){if(all(equal(gl_GlobalInvocationID,uvec3(0))))weight[0]=radiometry(ivec2(p.w,p.h)); return;}\n    ivec2 q=ivec2(gl_GlobalInvocationID.xy);')
    return shader

def build(model,t,vk=True):
    src=native.sources(model,model.stem)
    for k in ['runtime/cpu.cpp','runtime/model.h','game/pin.h']:
        p=t/k
        p.parent.mkdir(exist_ok=True)
        p.write_text(src[k])
    sp.run(['g++','-O3','-std=c++17','-ffp-contract=off',t/'runtime/cpu.cpp','-o',t/'cpu'],check=True)
    if not vk:return
    m=r.load(model)
    d=t/'runtime/vk'
    shutil.copytree(r.ROOT/'runtime/vk',d)
    s=(d/'main.cpp').read_text()
    s=s.replace('gate(m.version == 3)','gate(true)').replace(' * (gate ? 3 : 1)','').replace('(gate ? rgb : hidden)','hidden')
    s=s.replace('strip * 3 * c * 4','strip * c * 4').replace('strip * 12','strip * c * 4')
    s=s.replace('const size_t stride = size_t(w) * 12;','const size_t stride = size_t(w) * c * 4;')
    s=s.replace('first * stride * c, rows * stride * c','first * stride, rows * stride')
    s=s.replace('check(!fused || model.version == 3, "Fusion only for G2-F");',
                'check(fused && !half, "LNG3 requires FP32 fused"); require_model(argv[1]);')
    s=s.replace('d.init(half, model.version == 3)','d.init(false, true)')
    if m.version in (13,14):
        # Binding 0 is unused by the specialized shader. One transient scalar per frame.
        s=s.replace('        for (int first = 0; first < h; first += strip) {','        Params meter{w,h,c,0,1,7};\n        vkCmdPushConstants(cmd,d.pipelineLayout,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(meter),&meter);\n        vkCmdDispatch(cmd,1,1,1);\n        barrier();\n        for (int first = 0; first < h; first += strip) {')
    (d/'main.cpp').write_text('#include "../../game/pin.h"\n'+s)
    (d/'gate.comp').write_text(compute(m))
    cmd=['cmake','-S',d,'-B',t/'build','-DVulkan_INCLUDE_DIR='+os.environ['LNR_VK_HEADERS'],
         '-DVulkan_LIBRARY='+os.environ['LNR_VK_LIB'],'-DCMAKE_BUILD_TYPE=Release']
    sp.run(cmd,check=True)
    sp.run(['cmake','--build',t/'build','-j1'],check=True)

def stats(reference,actual):
    delta=np.abs(reference-actual)
    p99,peak=map(float,np.percentile(delta,[99,100]))
    return dict(p99=p99,max=peak,passed=bool(p99<=1e-5 and peak<=5e-5))

def check(model,vk=True,repeats=96):
    m=r.load(model)
    rng=np.random.default_rng(391)
    x=floats(rng.integers(256,size=(1,27,45,3),dtype='u1'))
    x[:,2:12,3:20]=.1
    x[:,13:18,20:]=.8
    with torch.no_grad():
        arrays=[a.permute(0,2,3,1).contiguous().numpy() for a in m.layers(r.tensor(x))]
    arrays.append((x+arrays[2]).clip(0,1))
    recordset=dict(model=digest(model.read_bytes()),input=digest(x.tobytes()),repeats=repeats)
    with tempfile.TemporaryDirectory(dir=r.WORK) as td:
        t=Path(td)
        build(model,t,vk)
        commands={'cpu':[t/'cpu',model,'45','27','layers']}
        if vk:commands['vk']=[t/'build/g2vk',model,'45','27','layers','fp32','stripe=7','fuse']
        for name,args in commands.items():
            p=sp.run(args,input=x.tobytes(),stdout=sp.PIPE,stderr=sp.PIPE)
            log=p.stderr.decode()
            if p.returncode:raise RuntimeError(log)
            raw=np.frombuffer(p.stdout,'<f4')
            row={}
            for a,k in zip(arrays,['first','second','residual','final']):
                b=raw[:a.size].reshape(a.shape)
                row[k]=stats(a,b)
                raw=raw[a.size:]
            if raw.size:raise ValueError('trailing values')
            args.remove('layers')
            res=sp.check_output(args,input=x.tobytes()*repeats,stderr=sp.DEVNULL)
            z=np.frombuffer(res,'<f4').reshape(repeats,*x.shape[1:])
            row['repeat']=stats(arrays[-1],z)
            row['screen']=int(np.abs(codes(z).astype(int)-codes(arrays[-1])).max())
            row['passed']=row['screen']<=1 and all(row[k]['passed'] for k in ('first','second','residual','final','repeat'))
            if name=='vk':
                meta=json.loads(log)
                row['device']=meta.get('device')
                row['shader']=digest(compute(m).encode())
            recordset[name]=row
    return recordset
if __name__=='__main__':
    import sys
    p=Path(sys.argv[1])
    evidence=check(p)
    record(r.WORK/(p.stem+'-parity.json'),evidence)
    print(evidence)
