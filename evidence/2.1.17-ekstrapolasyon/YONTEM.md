# Ekstrapolasyon deney düzeni

[Sonuçlar](README.md) · [Ham ölçümler](sonuc.json)

Yazılımsal Vulkan deneylerinde aynı ana dizine yerleştirilen kaynak ağaçları ve Python 3, NumPy, g++, slangc, glslangValidator, spirv-val, GNU ld ve lavapipe kullanıldı.

- `ekstra` bu [2.1.17 kaynak ağacıdır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/470134b9f015f512f67a7b077c7961140f268a57).
- `lab/pre` [özgün 2.1.17](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/51c9e0a75cec923a9ffc1da4ad832c0cd858244f) kaynaklarını, `lab/pre/spv` bu kaynaktan derlenmiş RenoDX gölgelendiricilerini içerir.
- `tone217/build/tests` içindeki [karşılaştırma aracı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/8955f90e183734a31ba20ac9fcfd71c2594dd495/tests) yalnız test sahneleri ve ölçüm için kullanıldı. İşlenen ürün çekirdeği `ekstra` dizininden alınır.
- `packing/simpleini` 2.1.17’nin sabitlediği SimpleIni alt modülü `6048871ea9ee0ec24be5bd099d161a10567d7dc2`.
- Aşağıdaki bölümleri başlıktaki adla `exlab` klasörüne kaydedin. `LEMMYLEVNI_VULKAN_HEADERS` değişkeni Vulkan başlık dizinidir. Sürücü olarak lavapipe seçilmelidir.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
set -e
export OPENBLAS_NUM_THREADS=1
# Linux'ta yerel slangc derleyicisini kullanın.
(
  cd lab/pre
  python3 -I -B - "$(command -v slangc)" "$(command -v glslangValidator)" <<'END'
from pathlib import Path
import importlib.util,sys
spec = importlib.util.spec_from_file_location("build","tools/build-mochizuki-renodx.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
b.slangc = lambda _: Path(sys.argv[1])
b.main("third_party/mochizuki","spv","scratch",sys.argv[2])
END
)
glslangValidator -V --target-env vulkan1.3 ekstra/tests/fast217.comp -o lab/net.spv
glslangValidator -V --target-env vulkan1.3 -DALTERNATE_EDIT ekstra/tests/fast217.comp -o lab/alt.spv
for test in exercise switch carrier gain ini; do
  python3 -B "exlab/$test.py" || exit 1
done
```

Sıra önemlidir. `switch.py` tarafından hazırlanan dosya daha sonraki iki deneyde kullanılır. Karşılaştırma desenlerindeki tek karelik basit filtreler ağ geçmişi taşımaz. `carrier.py`, sıfırlama işaretinin uygulanıp uygulanmadığını ayrı bir hafızalı filtreyle denetler. Bu ek deneyler eğitimli Mochizuki ağının görüntü kalitesini ölçmez.

## exercise.py

```python
from pathlib import Path
import subprocess as sp, json, sys, hashlib, os, tempfile, re
here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(root/'tone217/build/tests'))
import fast_compare as fc
import fast_scenes as scenes
import numpy as np
for key in list(os.environ):
    if key.startswith('NR_'): del os.environ[key]
os.environ['NR_RDX_DIRECT_READBACK']='1'
os.environ['LP_NUM_THREADS']='2'
core = root/'ekstra'/fc.CORE
spv = root/'lab/pre/spv'
tests=root/'tone217/build/tests'
stage = root/'ekstra/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
assert 'out.reno.fast_method = out.reno.fast_method == 4u ? 0u : out.reno.fast_method + 1u;' in stage.read_text()
assert 'RDX_F(reno_fast_passes_0, fast_passes[0],' in stage.with_name('MochizukiRenoOptions.inc').read_text()
def hashf(p):return hashlib.sha256(p.read_bytes()).hexdigest()
output={'source':hashf(core/'nr_renodx.cpp'),'spv':{}}
assert output['source']=='69f9ad66be69145645e777f15a567babe9824955ae8a3931e10de9cb7df91664'
for d in ['renodx', 'renodx-fast','renodx-prep','rdna4/include']:
    p=Path('third_party/mochizuki/windows/shaders')/d
    sp.run(['diff','-qr',root/'ekstra'/p,root/'lab/pre'/p],check=True)
shaders=root/'ekstra/third_party/mochizuki/windows/shaders/renodx-fast'
for sh in ['il','st_apply','st_prep','st_box']:
    p=spv/f'renodx_{sh}.spv'
    q=here/p.name
    sp.run(['glslangValidator','-V','--target-env','vulkan1.3','-I'+str(shaders),shaders/f'{sh}.comp','-o',q],check=True)
    assert hashf(p)==hashf(q),sh
    sp.run(['spirv-val','--target-env','vulkan1.3',q],check=True)
    output['spv'][p.name]=hashf(p)
fc.FILTERS=('sharp',)
def simulate(mode,n,filt,folder,dim):
    name = 'ref217' if mode=='fast' else mode
    out=folder / f'{name}-{filt}-{n}'
    proc=sp.run([folder/'fixture',filt+'.spv',spv,mode+str(n),out],cwd=folder,text=True,stderr=sp.STDOUT,stdout=sp.PIPE)
    if proc.returncode or any(s in proc.stdout for s in ('Validation Error', 'VUID-', 'SYNC-HAZARD', ' ERROR ')):
        print(proc.stdout[-5000:]);raise RuntimeError(mode)
    frame_ct=int(dim[2]*dim[3]*2)
    assert out.stat().st_size==int(np.prod(dim))*6
    calls=int(re.search(r'network_calls=(\d+)',proc.stdout)[1])
    assert calls==frame_ct*(n if mode=='real' else 1)+(dim[3]*2 if mode=='fast' else 0)
    print(filt,n,mode,frame_ct,calls)
    return out,calls
def run(kind):
    data={}
    with tempfile.TemporaryDirectory(dir=here) as d:
        folder=Path(d)
        if kind=='history':
            dim=(scenes.W,scenes.H,scenes.F,2*len(scenes.cuts))
            masks=scenes.generate(folder/'frames.bin')
        else:
            dim=(fc.W,fc.H,fc.F,fc.S)
            fc.generate_colour(folder)
        fc.build_filters(folder)
        fc.build(folder,False,tests,core,dim)
        for n in (2,3):
            for filt in ('sharp','soft'):
                fc.FILTERS=(filt,)
                key=f'{filt}{n}'
                data[key]={}
                paths=[]
                for mode in ('fast','ext','real'):
                    out,calls=simulate(mode,n,filt,folder,dim)
                    paths.append(out)
                    name='ref217' if mode=='fast' else mode
                    if kind=='history':
                        score=fc.history_score(folder,name,n,masks)
                        print('scores',score['history'],score['vs217']['mean'])
                    else:
                        score=fc.colour_score(folder,name,n,False)
                    data[key][mode]={'calls':calls, 'digest':hashf(out),'score':score}
                    if mode=='real':
                        ext=np.memmap(paths[1],mode='r',dtype='u1')
                        f0=np.memmap(paths[0],mode='r',dtype='u1')
                        r=np.memmap(paths[2],mode='r',dtype='u1')
                        data[key]['mae_vs_real']={k:float(np.abs(x.astype(np.int16)-r).mean()) for k,x in [('ext',ext),('fast',f0)]}
                        del ext,f0,r
                for p in paths:p.unlink()
            output[kind]=data
            (here/'result.json').write_text(json.dumps(output,indent=2))
    return data
for s in ('history','colour_sdr'):
    run(s)
print('PASS')
```

## switch.py

```python
from pathlib import Path
import subprocess as sp, json, sys, hashlib, os, tempfile, re
here = Path(__file__).resolve().parent
root=here.parent
for key in list(os.environ):
    if key.startswith('NR_'): del os.environ[key]
os.environ['NR_RDX_DIRECT_READBACK']='1'
os.environ['LP_NUM_THREADS']='1'
core = root/'ekstra/third_party/mochizuki/windows/src/core'
spv = root/'lab/pre/spv'
tests=root/'ekstra/tests'
txt=(tests/'fast217.cpp').read_text().split('// Do not bless')[0]
def change(a,b):
    global txt
    assert txt.count(a)==1,a
    txt=txt.replace(a,b)
change('VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 4','VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 6')
change('dp.maxSets = 2;', 'dp.maxSets = 3;')
change('Clip run(Gpu& gpu, Surrogate& net, const char* shaders, Mode mode, bool warm=false, bool edit=false, bool direct=false)', '''// Set no explicit reset on ordinary switch frames. Separate reference lanes are fresh every 3 frames.
int lane(int i, int n) {
    int plan[]={0,1,0,1,-n,1,0,-n};
    return plan[(i/3)%8];
}
Clip run(Gpu& gpu, Surrogate& net, const char* shaders, Mode mode, int n, bool mix=false, bool warm=false, bool edit=false, bool direct=false)''')
start=txt.index('    s.passes_mode=mode.method>=0;')
end=txt.index('    Stage stage(gpu,cfg);')
prefix=(root/'ekstra/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
mapping=next(l.strip() for l in prefix.splitlines() if 'out.reno.fast_method = out.reno.fast_method == 4u' in l).replace('out.reno.','s.')
txt=txt[:start]+'''    auto set_method = [&](int method){
        mode.method=method;
        s.passes_mode=mode.method>=0;
        s.passes=n;
        s.fast_method=mode.method==0 ? 4u:0u; // API
        '''+mapping+'''
        s.fast_interleaved_passes=2;
        s.fast_interleaved_preset=2;
        s.fast_edit_strength=2.f;
        s.fast_strength=mode.method<0 ? 2.f : float(n);
        s.fast_passes[0]=mode.method==1 ? s.fast_strength : 3.f;
        s.frame_reuse=false;
    };
    set_method(mode.method);
'''+txt[end:]
change('        draw(colour,motion,depth,i,mode);', '''        const bool swapped=mix && i && lane(i,n)!=lane(i-1,n);
        if (swapped) {
            set_method(lane(i,n));
            stage.set(s);
        }
        draw(colour,motion,depth,i,mode);''')
change('f.reset=resetFrame(i) || mode.resetEveryFrame;', 'f.reset=resetFrame(i) || (!mix && i%3u==0u);')
change('const bool restart=il && (f.reset || !i || !mode.hasMotion(i-1));','const bool restart=il && (swapped || f.reset || !i || !mode.hasMotion(i-1));')
change('require(pass<2,"Unexpected slot");','''require(pass < s.passes,"Unexpected slot");
            if (swapped && calls==0) require(reset,"Mode switch retained a stale input");
            if (mode.method==1) require(pass==0,"Wrong extrapolation slot");''')
change('require(calls==((mode.method==-2 || restart)?2u:1u),"Unexpected network count");','require(calls==(mode.method<0 ? s.passes : restart ? 2u : 1u),"Unexpected network count");')
change('require(facts.fast_passes==2.f,"Unexpected strength");','require(facts.fast_passes==(mode.method==1 ? float(n):2.f),"Unexpected strength");')
txt+=r'''
} // namespace
int main(int argc, char** argv) try {
    require(argc==3, "Expected model and folder");
    option("NR_RENODX_ROBUST","1");
    option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");
    option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false);
    Surrogate net(gpu,argv[1]);
    for(int n: {2,3}){
        for(int scenario:{0,1,2}){
            Mode mode {"shared",0};
            mode.depth=scenario==1;
            mode.vectors=scenario!=2;
            const Clip shared=run(gpu,net,argv[2],mode,n);
            mode.name="ext";
            mode.method=1;
            const Clip ext=run(gpu,net,argv[2],mode,n);
            mode.name="real";
            mode.method=-n;
            const Clip real=run(gpu,net,argv[2],mode,n);
            mode.name="switch";
            mode.method=lane(0,n);
            const Clip live=run(gpu,net,argv[2],mode,n,true);
            size_t changed=0;
            for(unsigned i=0;i<live.size();++i){
                const auto& ref=lane(i,n)==0 ? shared[i]:lane(i,n)==1 ? ext[i]:real[i];
                if (live[i]!=ref) ++changed;
            }
            std::printf("SWITCH %d %d %u switched %lu changed\n",n,scenario,N/3-1,changed);
            require(changed==0,"A live switch did not match separately reset reference");
        }
    }
    std::puts("PASS LIVE");
}
catch (const std::exception& e){
    std::fprintf(stderr,"%s\n",e.what());
    return 1;
}
'''
(here/'switch.cpp').write_text(txt)
sp.run(['g++','-std=c++20','-O2','-pthread','-I'+os.environ['LEMMYLEVNI_VULKAN_HEADERS'],'-I'+str(tests),'-I'+str(core),'switch.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o','switch'],cwd=here,check=True)
for filt in ['net','alt']:
    p=sp.run(['stdbuf','-oL',here/'switch',root/f'lab/{filt}.spv',spv],cwd=here,stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
    (here/f'{filt}.txt').write_text(p.stdout)
    print(filt, [x for x in p.stdout.splitlines() if 'SWITCH' in x][-7:])
    if p.returncode or any(s in p.stdout for s in ('Validation Error','VUID-','SYNC-HAZARD',' ERROR ')):
        print(p.stdout[-2800:])
        raise SystemExit(1)
print('PASS')
```

## carrier.py

```python
from pathlib import Path
import subprocess as sp, json, sys, os
here = Path(__file__).resolve().parent
root=here.parent
for key in list(os.environ):
    if key.startswith('NR_'): del os.environ[key]
os.environ['NR_RDX_DIRECT_READBACK']='1'
os.environ['LP_NUM_THREADS']='2'
core = root/'ekstra/third_party/mochizuki/windows/src/core'
spv = root/'lab/pre/spv'
tests=root/'ekstra/tests'
txt=(here/'switch.cpp').read_text()
def change(a,b):
    global txt
    assert txt.count(a)==1,a
    txt=txt.replace(a,b)
change('struct Surrogate\n{','''struct Surrogate
{
    float previous = 0.f;''')
change('li.setLayoutCount = 1;', '''VkPushConstantRange pc { VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(float) };
        li.pushConstantRangeCount=1;
        li.pPushConstantRanges=&pc;
        li.setLayoutCount = 1;''')
change('vkCmdDispatch(cmd,(W+7)/8,(H+7)/8,1);','''vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(float), &previous);
        vkCmdDispatch(cmd,(W+7)/8,(H+7)/8,1);''')
change('bool direct=false)','bool direct=false, bool negative=false)')
change('    Clip clip;','''    Clip clip;
    float features[3] {};
    unsigned owners[3] {};
    int last[3]={99,99,99};
    unsigned gated=0, swappedGates=0;
    unsigned clean=0, stale=0;''')
change('if (swapped && calls==0) require(reset,"Mode switch retained a stale input");','''if (swapped) {
                require(reset,"Mode switch retained a stale input");
                ++clean;
            }
            if (mode.method==1) {
                const auto info=stage.network_motion();
                require(!info.use && !info.history.image && !info.raw, "Unexpected interleaved model override");
            }
            // Diagnostic surrogate with a visible injected memory of the previous input.
            // Negative control only: drop the model reset on the first frame of a switched method.
            bool gate=owners[pass] && (!reset || (negative && swapped)) && f.motion.image;
            if (gate) ++gated;
            if (swapped && gate) ++swappedGates;
            if (gate && last[pass]!=mode.method) ++stale;
            net.previous=gate ? features[pass] : 0.f;
            last[pass]=mode.method;
            owners[pass]=i+1;
            features[pass]=0.12f + 0.07f*(pass+1) + 0.14f*net.previous;''')
change('    return clip;', '''    require(negative || (!stale && !swappedGates), "Stale feature crossed methods");
    if(mix) std::printf("TRACE clean=%u gated=%u cross=%u dropped=%d\\n",clean,gated,stale,int(negative));
    return clip;''')
change('for(int scenario:{0,1,2})','for(int scenario:{0,1,2,3})')
change('mode.depth=scenario==1;','''mode.depth=scenario==1 || scenario==3;
            mode.gainOnly=mode.depth;
            mode.intermittent=scenario==3;''')
change('const Clip live=run(gpu,net,argv[2],mode,n,true);','''const Clip live=run(gpu,net,argv[2],mode,n,true,false,false,true);
            const Clip poisoned=run(gpu,net,argv[2],mode,n,true,false,false,true,true);
            unsigned sensitivity=0;''')
change('if (live[i]!=ref) ++changed;', '''if (live[i]!=ref) ++changed;
                if (poisoned[i]!=ref) ++sensitivity;''')
change('require(changed==0,"A live switch did not match separately reset reference");','''std::printf("NEGATIVE sensitivity=%u scenario=%d\\n",sensitivity,scenario);
            require((scenario==2)==(sensitivity==0),"Invalid sensitivity control");
            require(changed==0,"A live switch did not match separately reset reference");''')
shader=(tests/'fast217.comp').read_text().replace('void main() {','layout(push_constant) uniform Guard {float previous;} g;\nvoid main() {').replace('base + edit','base + edit + g.previous * vec3(0.42,-0.19,0.1)')
(here/'carrier.comp').write_text(shader)
(here/'carrier.cpp').write_text(txt)
sp.run(['g++','-std=c++20','-O2','-pthread','-I'+os.environ['LEMMYLEVNI_VULKAN_HEADERS'],'-I'+str(tests),'-I'+str(core),'carrier.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o','carrier'],cwd=here,check=True)
for filt in ['sharp','soft']:
    sp.run(['glslangValidator','-V','--target-env','vulkan1.3',*(['-DALTERNATE_EDIT'] if filt=='soft' else []),'carrier.comp','-o','carrier.spv'],cwd=here,check=True)
    p=sp.run(['stdbuf','-oL',here/'carrier','carrier.spv',spv],cwd=here,stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
    (here/f'carrier-{filt}.txt').write_text(p.stdout)
    print(filt, [x for x in p.stdout.splitlines() if 'SWITCH' in x or 'NEGATIVE' in x])
    if p.returncode or any(s in p.stdout for s in ('Validation Error','VUID-','SYNC-HAZARD',' ERROR ')):
        print(p.stdout[-2800:])
        raise SystemExit(1)
print('PASS')
```

## gain.py

```python
from pathlib import Path
import subprocess as sp, os
here=Path(__file__).resolve().parent
root=here.parent
for key in list(os.environ):
    if key.startswith('NR_'): del os.environ[key]
os.environ['NR_RDX_DIRECT_READBACK']='1'
os.environ['LP_NUM_THREADS']='2'
core=root/'ekstra/third_party/mochizuki/windows/src/core'
tests=root/'ekstra/tests'
spv=root/'lab/pre/spv'
txt=(here/'switch.cpp').read_text().split('int main(int argc, char** argv) try')[0]
def ch(a,b):
    global txt
    assert txt.count(a)==1,a
    txt=txt.replace(a,b)
ch('int lane(int i, int n) {','''constexpr float values[] = {1.f,1.01f,1.25f,1.5f,1.99f,2.f,2.01f,2.5f,2.99f,3.f,2.f,1.f};
int lane(int i, int n) {''')
ch('bool direct=false)','bool direct=false, float strength=2.f)')
ch('s.fast_strength=mode.method<0 ? 2.f : float(n);','s.fast_strength=mode.method<0 ? 2.f : strength;')
start=txt.index('        const bool swapped=mix')
end=txt.index('        draw(colour',start)
txt=txt[:start]+'''        const bool swapped=mix && i && values[i%Length]!=values[(i-1)%Length];
        if (swapped) {
            strength=values[i%Length];
            set_method(1);
            stage.set(s);
        }
'''+txt[end:]
ch('f.reset=resetFrame(i) || (!mix && i%3u==0u);','f.reset=resetFrame(i);')
ch('mode.method==1 ? float(n):2.f','mode.method==1 ? strength:2.f')
txt+=r'''
int main(int argc,char**argv) try{
    option("NR_RENODX_ROBUST","1");
    option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");
    option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);
    Surrogate net(gpu,argv[1]);
    Mode mode {"ext",1};
    mode.depth=false;
    const Clip live=run(gpu,net,argv[2],mode,2,true,false,false,true,values[0]);
    mode.name="real1";
    mode.method=-1;
    const Clip real1=run(gpu,net,argv[2],mode,1);
    mode.method=1;
    mode.name="static";
    std::array<Clip,10> reference;
    for(unsigned j=0;j<10;++j){
        reference[j]=run(gpu,net,argv[2],mode,2,false,false,false,false,values[j]);
        if(j==0)require(reference[0]==real1,"1.00 does not match one real pass");
        if(j)require(reference[j]!=reference[j-1],"Separate gains yielded the same complete movie");
    }
    for(unsigned i=0;i<live.size();++i){
        const unsigned idx=i%Length==10 ? 5:i%Length==11 ? 0:i%Length;
        require(live[i]==reference[idx][i],"Live gain did not match fixed-gain reference");
    }
    std::printf("PASS gain %zu switched frames, 10 gain levels, exact 1.00\n",live.size());
}
catch (const std::exception& e){
    std::fprintf(stderr,"%s\n",e.what());
    return 1;
}
'''
(here/'gain.cpp').write_text(txt)
sp.run(['g++','-std=c++20','-O2','-pthread','-I'+os.environ['LEMMYLEVNI_VULKAN_HEADERS'],'-I'+str(tests),'-I'+str(core),'gain.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o','gain'],cwd=here,check=True)
for filt in ('net','alt'):
    p=sp.run(['stdbuf','-oL',here/'gain',root/f'lab/{filt}.spv',spv],cwd=here,stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
    (here/f'gain-{filt}.txt').write_text(p.stdout)
    print(filt, [x for x in p.stdout.splitlines() if 'PASS gain' in x])
    if p.returncode or any(s in p.stdout for s in ('Validation Error','VUID-','SYNC-HAZARD',' ERROR ')):
        print(p.stdout[-1400:])
        raise SystemExit(1)
print('PASS')
```

## ini.py

```python
from pathlib import Path
import re, tempfile, subprocess as sp, sys
SRC=Path("ekstra")
sys.path.insert(0,str(SRC/'tests/lemmylevni2'))
from case218 import HEAD,section,function
ini=Path("packing/simpleini")
def git(*args): return sp.check_output(["git","-C",str(SRC),*args]).decode()
assert sp.check_output(['git','-C',str(ini),'rev-parse','HEAD']).decode().strip()==git('ls-tree','HEAD','--','external/simpleini').split()[2]
def profile(name):
 def get(file):
    path='OptiScaler/'+file
    return (git('show','51c9e0a75cec923a9ffc1da4ad832c0cd858244f:'+path) if name=='Before' else (SRC/path).read_text()).lstrip('\ufeff')
 h=get("Config.h");s=get("Config.cpp");k=get("dlssnr/backend/MochizukiRenoKeys.inc")
 def mz(text,n):
    start=[m.start() for m in re.finditer('#define MZR_F',text)][n];end=text.index('#undef MZR_B',start)+len('#undef MZR_B')
    return text[start:end].replace('#include "dlssnr/backend/MochizukiRenoKeys.inc"',k)
 read=function(s,'std::optional<std::string> Config::readString')
 read=re.sub(r'    _log\.push_back\(.*\);','',read).replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)')
 return '\n'.join(['namespace '+name+' {',section(h, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
     function(s,'static inline bool isFloat('),function(s,'std::string GetBoolValue(std::optional<bool>'),function(s,'std::string GetFloatValue(std::optional<float>'),function(s,'std::string GetIntValue(std::optional<int>'),read,
     *[function(s,'std::optional<'+t+'> Config::read'+k).replace('Config::','') for t,k in [('bool','Bool'),('float','Float'),('uint32_t','UInt')]],
     'struct Profile { Profile* Instance() {return this;}',mz(h,0),'void Load(){',mz(s,0),'} void Save(){',mz(s,1),'} }; }'])
test=r"""
void persist() {std::string buf; assert(ini.Save(buf)>=0);ini.Reset();assert(ini.LoadData(buf)>=0);}
int main(){
 unsigned count=0;
 for(unsigned m=0;m<=4;++m) for(unsigned fast: {0u,1u}) for(float val: {1.f,1.25f,1.75f,2.f,2.5f,3.f}) for(int mode=0;mode<=2;mode++){
    ini.Reset();
    ini.SetValue("XeFG","InterpolationCount","4");
    Before::Profile old; old.MochizukiRenoFastMethod=m; old.MochizukiRenoPassesMode=fast; old.MochizukiRenoFastStrength=val;
    old.MochizukiFrameReuse=true; old.Save(); persist();
    if(mode==1) ini.SetValue("DlssNr", "MochizukiRenoFastUseExtrapolation","auto");
    if(mode==2) ini.SetValue("DlssNr", "MochizukiRenoFastUseExtrapolation","invalid");
    for(bool enabled:{false,true,false}) {
      Now::Profile x;x.Load();
      if(enabled || count==0)assert(!x.MochizukiRenoFastUseExtrapolation.value_or_default());
      x.MochizukiRenoFastUseExtrapolation=enabled;x.Save();persist();
      Now::Profile y;y.Load();
      assert(y.MochizukiRenoFastUseExtrapolation.value_or_default()==enabled);
      assert(y.MochizukiRenoFastStrength.value_or_default()==val && y.MochizukiRenoFastMethod.value_or_default()==m);
      assert(y.MochizukiRenoPassesMode.value_or_default()==fast && y.MochizukiFrameReuse.value_or_default());
      Before::Profile z;z.Load();assert(z.MochizukiRenoFastStrength.value_or_default()==val && z.MochizukiRenoFastMethod.value_or_default()==m);
      z.Save();persist();
      Now::Profile w;w.Load();assert(w.MochizukiRenoFastUseExtrapolation.value_or_default()==enabled);
      assert(std::string(ini.GetValue("XeFG","InterpolationCount",""))=="4");
      ++count;
    }
 }
 std::cout<<"PASS "<<count<<" serialized switches and old/new profile round trips\n";
}
"""
test=test.replace('for(bool enabled:', 'bool prior=false;for(bool enabled:').replace('if(enabled || count==0)assert(!x.MochizukiRenoFastUseExtrapolation.value_or_default());','assert(x.MochizukiRenoFastUseExtrapolation.value_or_default()==prior); prior=enabled;')
code='\n'.join([HEAD.split('struct Ini {')[0], '#include <SimpleIni.h>\nCSimpleIniA ini;',profile('Before'),profile('Now'),test])
with tempfile.TemporaryDirectory() as d:
 exe=Path(d)/'test'
 sp.run(['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',SRC/'OptiScaler','-isystem',ini,'-x','c++','-','-o',exe],input=code,text=True,check=True)
 sp.run([exe],check=True)
```

## Geçiş modu listesini fareyle sınama

Aşağıdaki altı dosyayı boş bir `excombo` dizininde oluşturun. Linux üzerinde g++ (C++20), ASan, UBSan, FreeType ve Python 3 kullanıldı. `ekstra` dizinindeki gömülü ImGui kaynakları ve Hack yazı tipi kullanılır. Pencere açmadan çizim komutları ve fare olayları işlenir. Ayar değerleri iki küçük sayaçlı nesneyle temsil edilir. Menü bileşeni, çeviri tablosu ve çeviri işlevleri ürün kodundan alınır.

```bash
cd excombo
bash core.sh && bash check.sh && bash negative.sh
```

Son komut yalnız test kopyasında iki hızlı seçeneğin yerini değiştirir. Beklenen sonuç sıralama denetiminin bu hatayı yakalamasıdır.

### env.sh

```bash
set -eu
export TMPDIR="$PWD" PYTHONDONTWRITEBYTECODE=1 ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
src=../ekstra
opt="$src/OptiScaler"
gui="$opt/include/imgui"
i18n="$opt/menu/i18n"
CXX=(g++ -std=c++20 -I"$opt/include" -I"$gui" -I"$i18n" -I"$src/external/freetype" -DIMGUI_ENABLE_TEST_ENGINE -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie -O0)
```

### core.sh

```bash
source ./env.sh
pids=()
for f in "$gui"/{imgui,imgui_draw,imgui_widgets,imgui_tables,misc/freetype/imgui_freetype}.cpp; do
  "${CXX[@]}" -c "$f" > "${f##*/}.log" 2>&1 &
  pids+=($!)
done
for pid in "${pids[@]}";do wait "$pid";done
```

### picker.py

```python
from pathlib import Path
src=Path('../ekstra')
opt=src/'OptiScaler'
cpp=(opt/'menu/i18n/MenuLocale.cpp').read_text()
run=(src/'tests/lemmylevni2/run.py').read_text()
exec(run[run.index('def cut('):run.index("MOCHI = ")])
mt=(src/'tests/lemmylevni2/menu_tr210.py').read_text()
exec(mt[mt.index('program = r'):mt.index('int main() {')]+("'''"+"\n"))
menu=(opt/'dlssnr/DlssNr_Menu.cpp').read_text()
picker=cut(menu,'static int PassMode217(', '// The settings of one MochizukiRenoKeys.inc group')
assert picker and picker.count('ImGui::Combo(')==1 and 'Shared Fast 2 Pass' in picker
plain=r'''
#include <array>
#include <cmath>
#include <set>
#include <map>
#include "MenuLocaleImGui.h"
template<class T>struct Pref {
    T v{}; unsigned writes{};
    T value_or_default() const { return v; }
    Pref& operator=(T next){ v=next; writes++; return *this; }
};
struct Config {
 Pref<unsigned> MochizukiRenoPassesMode;
 Pref<bool> MochizukiRenoFastUseExtrapolation;
};
void HelpMarker(const char* msg){assert(!std::string(MenuLocale::Text(msg)).empty());}
'''
Path('picker.cpp').write_text(program + plain + picker + '\n#undef ImGui\n' + Path('mouse.cpp').read_text())
```

### mouse.cpp

```cpp
#include "../ekstra/OptiScaler/menu/font/Hack_Compressed.h"
using std::string;
using Labels=std::array<string,3>;
const Labels rows[2]={{"Real passes","Shared Fast 2 Pass","Fast extrapolation"},{"Gerçek geçişler","Ortak Hızlı 2 Geçiş","Ekstrapolasyon"}};
const string title[]={"Passes mode","Geçiş modu"};
std::map<ImGuiID, ImRect> regions;
std::vector<std::pair<string,ImGuiID>> items;
void ImGuiTestEngineHook_ItemAdd(ImGuiContext*, ImGuiID id, const ImRect& bb, const ImGuiLastItemData*) { if(id)regions[id]=bb; }
void ImGuiTestEngineHook_ItemInfo(ImGuiContext*, ImGuiID id, const char* label, ImGuiItemStatusFlags) {
    if(id && label && GImGui->BeginComboDepth>0)items.emplace_back(label,id);
}
void ImGuiTestEngineHook_Log(ImGuiContext*, const char*, ...) {}
const char* ImGuiTestEngine_FindItemDebugLabel(ImGuiContext*, ImGuiID){return nullptr;}
static int frames=0, clicks=0, actions=0, switches=0, cancels=0, stays=0;
void test(float scale, int initialLang) {
    auto* ctx=ImGui::CreateContext();
    auto& io=ImGui::GetIO();
    io.IniFilename=nullptr;
    io.LogFilename=nullptr;
    io.DeltaTime=1.f/60.f;
    io.DisplaySize={1920.f,1080.f};
    ImGui::GetStyle().ScaleAllSizes(scale);
    ImFont* font=io.Fonts->AddFontFromMemoryCompressedBase85TTF(hack_compressed_compressed_data_base85,14.f);
    io.FontDefault=font;
    float minTextPad=999.f;
    assert(font);
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;
    auto consume=[&](){
        for(auto* t:ImGui::GetPlatformIO().Textures) {
            if (t->Status==ImTextureStatus_WantCreate || t->Status==ImTextureStatus_WantUpdates) {
                assert(t->Width>0 && t->Height>0 && t->GetPixels());
                if(t->Status==ImTextureStatus_WantCreate) t->SetTexID((ImTextureID)(t->UniqueID+100));
                t->SetStatus(ImTextureStatus_OK);
            } else if(t->Status==ImTextureStatus_WantDestroy){
                t->SetTexID(ImTextureID_Invalid);t->SetStatus(ImTextureStatus_Destroyed);
            }
        }
    };
    ctx->TestEngineHookItems=true;
    Config c;
    int lang=initialLang;
    auto setlang=[&](int value){
        lang=value;
        auto code=lang?"tr":"en";
        MenuLocale::Request(code);
        MenuLocale::ApplyPending(io.Fonts);
        assert(MenuLocale::ActiveCode()==string(code));
    };
    setlang(initialLang);
    int after=-1;
    ImVec2 picker;
    string out;
    ImGuiID combo=0;
    auto frame=[&](ImVec2 cursor,int event=-1){
        regions.clear(); items.clear();
        io.AddMousePosEvent(cursor.x,cursor.y);
        if(event!=-1)io.AddMouseButtonEvent(ImGuiMouseButton_Left,event!=0);
        ImGui::NewFrame();
        ImGui::PushFontSize(std::round(14.f*scale));
        ImGui::SetNextWindowPos({70,75});
        ImGui::SetNextWindowSize({550*scale,310*scale});
        ImGui::Begin("NR",nullptr,ImGuiWindowFlags_NoMove|ImGuiWindowFlags_NoResize|ImGuiWindowFlags_NoCollapse);
        for(auto& row:rows[lang]){
            float space=std::floor(220*scale)-ImGui::GetFrameHeight()-ImGui::GetStyle().FramePadding.x;
            minTextPad=std::min(minTextPad,space-ImGui::CalcTextSize(row.c_str()).x);
            assert(minTextPad>=0);
            for(const char* at=row.c_str();*at;){
                unsigned int cp;
                int count=ImTextCharFromUtf8(&cp,at,nullptr);
                assert(count>0 && font->IsGlyphInFont((ImWchar) cp));
                at+=count;
            }
        }
        ImGui::SetNextItemWidth(220*scale);
        ImGui::LogToBuffer();
        after=PassMode217(&c);
        out=ctx->LogBuffer.c_str();
        ImGui::LogFinish();
        if(!combo)combo=ctx->LastItemData.ID;
        assert(combo && ctx->LastItemData.ID==combo);
        picker=ImGui::GetItemRectMin()+ImVec2(70*scale,ImGui::GetFrameHeight()/2);
        ImGui::End(); ImGui::PopFontSize();
        ImGui::Render();consume();
        assert(ImGui::GetDrawData()->TotalVtxCount>0);
        frames++;
    };
    auto check=[&](int m){
        assert(after==m);
        assert(c.MochizukiRenoPassesMode.v == unsigned(m!=0));
        assert(c.MochizukiRenoFastUseExtrapolation.v == (m==2));
    };
    auto closed=[&](int m){
        check(m);
        assert(ctx->OpenPopupStack.Size==0);
        assert(out.find(title[lang])!=string::npos);
        for(int k=0;k<3;k++)assert((out.find(rows[lang][k])!=string::npos)==(k==m));
    };
    auto popup=[&](int m,int to){
        check(m);
        assert(ctx->OpenPopupStack.Size==1);
        if(items.size()!=3){std::cerr<<"List count="<<items.size()<<" visible="<<out<<" items ";for(auto [s,id]:items)std::cerr<<"["<<s<<"] ";std::cerr<<"\n";}
        assert(items.size()==3);
        std::set<ImGuiID> seen;
        float y=0;
        for(int k=0;k<3;k++){
            assert(items[k].first==rows[lang][k]);
            auto id=items[k].second;
            assert(id && seen.insert(id).second);
            auto b=regions.at(id);
            assert(b.Min.y>=y-0.5f);
            assert(b.Max.x<io.DisplaySize.x && b.Max.y<io.DisplaySize.y && b.Min.x>0);
            assert(b.GetWidth()>0 && b.GetHeight()>0);
            y=b.Max.y;
        }
        return regions.at(items[to].second).GetCenter();
    };
    auto click=[&](ImVec2 p){
        frame(p);frame(p,1);frame(p,0);frame(p);frame(p);
        clicks++;
    };
    frame({2,2});frame({2,2});
    int mode=0;
    closed(mode);
    // Euler circuit on the complete directed 3-state graph, with self-loops.
    for(int cycle=0;cycle<25;cycle++){
        if(cycle>0)setlang(!lang);
        for(int target:{0,1,1,2,2,0,2,1,0}){
            frame({2,2});closed(mode);
            unsigned beforeF=c.MochizukiRenoPassesMode.writes;
            unsigned beforeX=c.MochizukiRenoFastUseExtrapolation.writes;
            click(picker);
            auto rowCenter=popup(mode,target);
            if(cycle%5==4){
                click({12,12});
                closed(mode);
                assert(c.MochizukiRenoPassesMode.writes==beforeF && c.MochizukiRenoFastUseExtrapolation.writes==beforeX);
                cancels++;click(picker);
                rowCenter=popup(mode,target);
            }
            if(cycle%5==2){
                setlang(!lang);
                frame(picker); frame(picker);
                rowCenter=popup(mode,target);
            }
            click(rowCenter);closed(target);
            assert(c.MochizukiRenoPassesMode.writes==beforeF+((mode==0)!=(target==0)));
            assert(c.MochizukiRenoFastUseExtrapolation.writes==beforeX+((mode==2)!=(target==2)));
            if(mode==target)stays++;else switches++;
            actions++;
            mode=target;
        }
    }
    for(auto* t:ImGui::GetPlatformIO().Textures){t->SetTexID(ImTextureID_Invalid);t->SetStatus(ImTextureStatus_Destroyed);}
    ImGui::DestroyContext(ctx);
    std::cout<<"PASS initial="<<(initialLang?"tr":"en")<<" scale="<<scale<<" min_text_pad_px="<<minTextPad<<" choices=225 cancels=45\n";
}
int main(){
    IMGUI_CHECKVERSION();
    std::cout<<std::unitbuf;
    for(float scale:{0.6f,1.f,1.25f,1.3f,1.5f,1.75f,2.f})for(int lang=0;lang<2;lang++)test(scale,lang);
    std::cout<<"PASS actual Dear ImGui "<<IMGUI_VERSION<<" frames="<<frames<<" clicks="<<clicks<<" choices="<<actions
             <<" changes="<<switches<<" same="<<stays<<" cancels="<<cancels<<"\n";
}
```

### check.sh

```bash
source ./env.sh
python3 -B picker.py
"${CXX[@]}" picker.cpp *.o -l:libfreetype.so.6 -o picker
./picker
```

### negative.sh

```bash
source ./env.sh
ulimit -c 0
python3 -B picker.py
python3 -B - <<'PY'
from pathlib import Path
p=Path('picker.cpp')
s=p.read_text()
swap=r'Real passes\0Shared Fast 2 Pass\0Fast extrapolation\0'
assert s.count(swap)==1
Path('neg.cpp').write_text(s.replace(swap,r'Real passes\0Fast extrapolation\0Shared Fast 2 Pass\0'))
PY
"${CXX[@]}" neg.cpp *.o -l:libfreetype.so.6 -o neg
if ./neg > negative.log 2>&1; then exit 1; fi
grep -F 'items[k].first==rows[lang][k]' negative.log
echo 'PASS negative control rejected swapped Fast and Extrapolation rows'
```
