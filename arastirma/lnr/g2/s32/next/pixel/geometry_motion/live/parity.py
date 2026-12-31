"""GL/CPU parity on open, synthetic X and D/V with subpixel disocclusions."""
from pathlib import Path
import argparse,subprocess as sp,tempfile
import gplay as g
from gprobe import WORK,np,proof,save,need
from engine.parity_pixel import samples,errors,passed
from package32 import unique

def probe_source():
    code=(g.P/'engine/gl_probe.cpp').read_text()
    # Only replace transfer functions for linear FP32 I/O, retain response and geometry.
    code=unique(code,r'''    if(trace)text.insert(text.find('\n')+1,"#define PIXEL_TRACE 1\n");''','''    if(trace){
        for(auto name:{"vec3 lin(vec3 u){","vec3 enc(vec3 u){"}){
            const size_t start=text.find(name)+std::strlen(name);
            text.replace(start,text.find('}',start)-start,"return u;");
        }
    }''')
    code=unique(code,'#include <iostream>','#include <iostream>\n#include <cstring>')
    code=unique(code,'int count=!trace?1:model.version==15?11:13;', '''int count=1;
    GLuint geometry[2];
    glGenTextures(2,geometry);
    for(int k=0;k<2;k++){
        glActiveTexture(GL_TEXTURE1+k);
        glBindTexture(GL_TEXTURE_2D,geometry[k]);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA32F,w,h,0,GL_RGBA,GL_FLOAT,nullptr);
        glUniform1i(glGetUniformLocation(program,k?"GeoPrev":"GeoNow"),1+k);
    }
    glActiveTexture(GL_TEXTURE0);
    std::vector<char> planes(size_t(w)*h*16);''')
    code=unique(code,'        for(int j=0;j<count;j++){','''        for(int k=0;k<2;k++){
            if(!std::cin.read(planes.data(),planes.size()))throw std::runtime_error("geometry size");
            glActiveTexture(GL_TEXTURE1+k);
            glTexSubImage2D(GL_TEXTURE_2D,0,0,0,w,h,GL_RGBA,GL_FLOAT,planes.data());
        }
        glActiveTexture(GL_TEXTURE0);
        for(int j=0;j<count;j++){''')
    return unique(code,'glDeleteTextures(2,tex);','glDeleteTextures(2,geometry);glDeleteTextures(2,tex);')

def run(model,output):
    label=model.parent.name if model.name=='model.lnr' else model.stem
    src=g.geo_sources(model,label)
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        folder=Path(temp)
        code=probe_source()
        for name,value in dict(src,**{'probe.cpp':code}).items():
            path=folder/name
            path.parent.mkdir(exist_ok=True)
            path.write_text(value)
        env=g.runner.g.env(g.runner.SDK,folder/'compiler')
        env.update(SDL_VIDEODRIVER='offscreen',LIBGL_ALWAYS_SOFTWARE='1',LP_NUM_THREADS='1')
        env.pop('DISPLAY',None)
        flags=['g++','-I',folder,'-std=c++17','-O3','-ffp-contract=off']
        sp.run(flags+['runtime/cpu.cpp','-o','cpu'],cwd=folder,check=True,env=env)
        sp.run(flags+['probe.cpp','-o','gl','-lSDL2','-l:libGL.so.1'],cwd=folder,check=True,env=env)
        a=samples()
        n,h,w,_=a.shape
        rng=np.random.default_rng(2027)
        now=rng.uniform(-2,2,size=(n,h,w,4)).astype('f')
        now[...,0]=6
        now[:,:,w//3:2*w//3,0]=2
        now[...,-1]=now[...,0]*1.125
        old=now.copy()
        old[...,0]=now[...,3]
        old[:,:,w//3-2:2*w//3-2,0]=2*1.125
        now[0,...,1:]=0
        old[0]=0
        now[1,::9,::11,:]=0
        now[2,...,1:3]=[.25,-.5]
        now[3,...,1:3]=[0,0]
        linear=proof.floats(a[...,:3])
        full=np.concatenate((linear,a[...,3:].astype('f')/255),-1)
        def pack(x,flip=False):
            return b''.join((u[::-1] if flip else u).tobytes() for frame in zip(x,now,old) for u in frame)
        args=[model,str(w),str(h)]
        raw=sp.check_output([folder/'cpu',*args],input=pack(linear),env=env,timeout=180)
        cpu=np.frombuffer(raw,'<f4').reshape(linear.shape)
        def execute(data,mode):
            q=sp.run([folder/'gl',*args,mode],input=pack(data,True),cwd=folder,
                     env=env,capture_output=True,timeout=180)
            if q.returncode:raise RuntimeError(q.stderr.decode()[-480:])
            return np.frombuffer(q.stdout,data.dtype).reshape(data.shape)[:,::-1],q.stderr.decode().strip()
        fp32,renderer=execute(full,'trace')
        screen,_=execute(a,'screen')
        fp=errors(cpu,fp32[...,:3])
        rgb=errors(proof.codes(cpu),screen[...,:3])
        alpha=bool(np.array_equal(screen[...,3],a[...,3]) and np.array_equal(fp32[...,3],full[...,3]))
        result=dict(model=g.sha(model),shader=g.digest(src['game/filter.h'].encode()),renderer=renderer,
          precision='FP32',frames=n,width=w,height=h,probe=g.digest(code.encode()),
          inputs=g.digest(pack(full)),code=g.sha(Path(__file__)),fp32=fp,rgb8=rgb,alpha=alpha,
          valid=bool(alpha and passed(fp) and rgb['peak']<=1))
        save(output,result)
        print(result,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    a=p.parse_args()
    if not a.output.isalnum():raise ValueError('output label')
    run(a.model.resolve(),WORK/(a.output+'.json.gz'))
