"""Larch gösterim adımındaki yerel gözlemleri geçici bir kopyada RGB8'e kodla."""
from pathlib import Path
from summary import D,ROOT,sha,read
from gaptrace import invoke,replace
import os,sys,shutil,tempfile,json

WORK=Path('/workspace/scratch/occupancy')
NETS=('base','alt')
CLEAN='a67e3df91a111a95dbec12d83771458dea52d31274fc6317a59c053d4882da27'
GAPTRACE='a054ba1c744e0b640b297536e3f466aafd643867233f584b437b76a02f2a553b'
BIN={'gap':6,'age':6,'usable':2,'slot':2,'aux':6,'raw':5,'colour':5,
     'colour_delta':5,'trust':3,'used':3,'late':3,'motion':2,'sum_colour':2}

# Sayısal sınıflar doğrudan FP32'de seçilir. Herhangi bir alanın üçlü
# çıkıştan okunabilmesi için bütün karışık tabanlar 24 bite sığar.
HELP=r"""
uint oc_frac(float v){return v==0.?0u:v<=.25?1u:v<=.5?2u:v<=.75?3u:v<1.?4u:5u;}
uint oc_aux(float v){return v<0.?0u:v==0.?1u:v<=.5/255.?2u:v<=1./255.?3u:v<3./255.?4u:5u;}
uint oc_mag(float v){return v==0.?0u:v<=.5/255.?1u:v<=1./255.?2u:v<=3./255.?3u:4u;}
uint oc_limit(float v){return v<=0.?0u:v<1.?1u:2u;}
float oc_colour(vec3 v){return max(abs(v.r-v.g),abs(v.b-v.g));}
"""
END=r"""
    if(!in_group()) return vec3(1.);
    uvec2 locO=gl_GlobalInvocationID.xy;
    if(locO.y==0u && locO.x<256u) return vec3(locO.x,255u-locO.x,locO.x^85u)/255.;
    uint atO=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
    vec4 localO=now_at(atO);
    vec3 diffO=localO.rgb-own_at(atO).rgb;
    float estO=1.1220703125*(2./(2.-.4*gap)-1.)*oc_colour(base-x);
    if(any(isnan(vec4(diffO,estO))) || any(isinf(vec4(diffO,estO))) ||
       any(isnan(localO)) || any(isinf(localO)) ||
       !(gap>=0. && gap<=1. && g_new>=0. && g_new<=1. && v4_change>=-1. &&
         g_used>=0. && g_used<=1. && g_late>=0. && localO.a>=0. && localO.a<=1.))
        return vec3(1.);
    uint wordO=oc_frac(gap);
    wordO=6u*wordO+oc_frac(g_new);
    wordO=2u*wordO+uint(v4_valid);
    wordO=2u*wordO+pc.slot;
    wordO=6u*wordO+oc_aux(v4_change);
    wordO=5u*wordO+oc_mag(v4_abs(localO.rgb));
    wordO=5u*wordO+oc_mag(oc_colour(localO.rgb));
    wordO=5u*wordO+oc_mag(oc_colour(diffO));
    wordO=3u*wordO+oc_limit(localO.a);
    wordO=3u*wordO+oc_limit(g_used);
    wordO=3u*wordO+oc_limit(g_late);
    wordO=2u*wordO+uint(motionO);
    wordO=2u*wordO+uint(estO>1./255.);
    return vec3(wordO&255u,(wordO>>8u)&255u,wordO>>16u)/255.;
"""

def instrument(src):
    fn='vec3 v4_picture(vec3 x,vec3 p,vec3 q){'
    src=replace(src,fn,HELP+fn+'\n    bool motionO=false;')
    add='    d+=vec3((1.-gap)*(((deltaF.r+deltaF.g)+deltaF.b)/3.));'
    src=replace(src,add,add+'\n        motionO=(((deltaF.r+deltaF.g)+deltaF.b)/3.)!=0.;')
    return replace(src,'    return base+clamp(y,-reach,reach);',END)

BODY=r"""
    VkPhysicalDeviceProperties dev{};
    vkGetPhysicalDeviceProperties(gpu.physical,&dev);
    require(dev.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU,"CPU Vulkan device required");
    std::cout<<"DEVICE "<<dev.deviceName<<std::endl;
    std::ofstream out(argv[4],std::ios::binary);
    require(bool(out),"capture path");
    for(int s=0;s<3;s++)for(int e=walk30;e<=flash6;e++){
        selectScene(s,e);
        const auto mask=cohort();
        auto a=run(gpu,net,tap,argv[2],3,true,moving());
        auto b=run(gpu,net,tap,argv[2],3,false,moving());
        verifyPair(a,b);
        auto c=run(gpu,net,tap,argv[3],3,true,moving());
        auto d=run(gpu,net,tap,argv[3],3,false,moving());
        verifyPair(c,d);
        equalInputs(a,c);equalInputs(b,d);
        std::vector<unsigned char> log;
        for(const Played* p:{&c,&d}){
            for(int t=1;t<int(Length);t++)for(int x=0;x<256;x++){
                const auto* v=&p->rgb[t][3*x];
                if(!(v[0]==x&&v[1]==255-x&&v[2]==(x^85))){
                    std::cerr<<"calibration "<<t<<" "<<x<<" "<<int(v[0])<<" "<<int(v[1])<<" "<<int(v[2])<<std::endl;
                    require(false,"round-trip calibration");
                }
            }
            for(int age=0;age<6;age++)for(auto [j,start]:mask){
                require(start>0 && start+age<int(Length) && j/3/int(W)>0,"cohort bounds");
                const auto* v=&p->rgb[start+age][j];
                log.insert(log.end(),v,v+3);
            }
        }
        require(log.size()==2*6*3*mask.size(),"capture length");
        out.write((const char*)log.data(),log.size());
        require(bool(out),"capture error");
        std::cout<<"CASE "<<surfaceNames[s]<<" "<<eventNames[e]<<" "<<mask.size()<<std::endl;
    }
    out.close();
    require(bool(out),"capture close");
    return 0;
"""

def harness():
    raw=(D.parent/'isik/after.cpp').read_text()
    body=raw[:raw.index('    int frames=0;')]+BODY+raw[raw.index('}catch(const std::exception& e)'):]
    head=body[:body.index('    require(argc==7,')]
    tail=body[body.index('    option("NR_RENODX_ROBUST"'):body.index('    const std::string names[]')]
    return '#include <fstream>\n'+head+'    require(argc==5,"net larch observation output");\n'+tail+body[body.index('    Gpu gpu;'):]


def inputs():
    files=[D/'occupancy_capture.py',D/'gaptrace.py',D/'groveshader.py',D/'groveplan.py',
           D/'evidence/gaptrace.json',D/'evidence/parity_grove.json',D/'evidence/sparsegrey.json',
           D.parent/'isik/after.cpp',D.parent/'lab/test.cpp',D.parent/'lab/make.py',D.parent/'v3.sha256']
    assert sha(D/'evidence/gaptrace.json')==GAPTRACE
    assert read('parity_grove')['results']['larch']['clean']==CLEAN
    return {str(f.relative_to(ROOT)):sha(f)for f in files}


def build(tmp,base,clean):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    assert sha(clean)==CLEAN
    invoke(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    src=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
    (tmp/'lab.inc').write_text(replace(src,'void paintLab(','void paintBase('))
    (tmp/'capture.cpp').write_text(harness())
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'capture.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'capture')
    invoke(tmp/'capture','--self-check')
    cmd=['glslangValidator','-V','--target-env','vulkan1.3']
    for k,program in [('larch',clean.read_text()),('observation',instrument(clean.read_text()))]:
        folder=tmp/k
        folder.mkdir()
        for binary in base.glob('*.spv'):
            shutil.copyfile(binary,folder/binary.name)
        src=folder/'trace.comp'
        src.write_text(program)
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            invoke(*cmd,'-DLEMMY_SADE',*flags,'-I'+str(fast),src,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)
    for net in NETS:
        spv=tmp/(net+'.spv')
        flags=[] if net=='base' else ['-DALTERNATE_EDIT']
        invoke(*cmd,*flags,'tests/fast217.comp','-o',spv)
        invoke('spirv-val','--target-env','vulkan1.3',spv)


def run(tmp,base,clean):
    pins=inputs()
    build(tmp,base,clean)
    generated={str(f.relative_to(tmp)):sha(f)for f in sorted(tmp.rglob('*'))
               if f.is_file() and f.suffix in ('.cpp','.spv','.inc','.comp')}
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    results={}
    print('compiled',flush=True)
    for net in NETS:
        out=tmp/(net+'.bin')
        result=invoke(tmp/'capture',tmp/(net+'.spv'),tmp/'larch',tmp/'observation',out,env=env)
        names=[s[7:]for s in result.splitlines()if s.startswith('DEVICE ')]
        assert len(names)==1 and 'llvmpipe' in names[0]
        sizes={}
        for line in result.splitlines():
            if line.startswith('CASE '):
                _,surface,event,count=line.split()
                sizes[surface+'/'+event]=int(count)
        assert len(sizes)==18 and out.stat().st_size==36*sum(sizes.values())
        results[net]=dict(device=names[0],sizes=sizes,raw_sha256=sha(out))
        print(net,sizes,flush=True)
    assert inputs()==pins
    return dict(inputs=pins,generated=generated,networks=results,frames=1728,
                binaries={f.name:sha(f)for f in sorted(base.glob('*.spv'))},
                compiler=invoke('glslangValidator','--version').splitlines()[0])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler kapalı')
    WORK.mkdir(exist_ok=True)
    os.environ['TMPDIR']=str(WORK)
    tmp=Path(tempfile.mkdtemp(dir=WORK))
    print(tmp,flush=True)
    base=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:
        src=Path(sys.argv[2]).resolve()
    else:
        invoke(sys.executable,'-B',D/'groveshader.py',tmp/'shader')
        src=tmp/'shader/larch_clean.comp'
    meta=run(tmp,base,src)
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))
