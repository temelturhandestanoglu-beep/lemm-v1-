"""Diagnostics for the real standard Silver graph. See silver/WAVE-PLAN.md.

Use the CPU-only Wave32 host and driver tools from the pinned earlier study.
Network, RenoDX and V3 come from 2.1.22. Only synthetic inputs go to this host.
"""
import argparse
import concurrent.futures
import csv
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import origin223 as origin
from origin223 import BASE, CORE, once, sha, WEIGHTS
from edge_vk223 import PACKAGE

PIN = 'e0aa05413f9da57d9d8dd0b14a1d62d4565efc5c'
SILVER = '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
FROZEN = 'f315c580c0157e5e9c4c3cb5f79aabf05f18b25fe913b3cd98e851d011302aa5'
ROUTES = ('off', 'dual', 'trial', 'bands')
ORIGINAL_TOOL='e9c74e3d3cd6d3a58d9022c69e604c448ef56a7aa81ea173aa004de41410c115'
SCENE = '''            const unsigned edge=y<160 ? 160 : 144+8*t;
            const bool moving=(y>=160 && x<edge && t!=0);
            auto p=colour.mapped+y*colour.pitch+4*x;
            p[0]=p[1]=p[2]=x<edge?40:150;
            if (y>=160 && y<192 && x>=80 && x<82) {
                p[0]=245; p[1]=210; p[2]=100;
            }
            p[3]=255;
            uint16_t mv[2]={uint16_t(moving ? 0xc800 : 0),0};
'''
SAVE = '''
        require(ran==calls && histories==t && stage.pass_path()==2 && stage.facts().interleaved &&
                !stage.facts().fast_fallback && !stage.facts().il_missing && !stage.facts().hdr_mode &&
                dispatches==calls*153 && !stage.facts().il_depth_bound, "inactive path");
#ifdef CAPTURE
        require(shaped==(profile!=0 || dual),"wrong look path");
        for (unsigned i=0;i<calls;i++) {
            dump.put(char(slots[i]));
            dump.write((const char*)inputs.mapped[i],Tap::bytes);
            dump.write((const char*)answers.mapped[i],Tap::bytes);
        }
        for(unsigned i=0;i<2;i++) dump.write((const char*)output.mapped[i],Tap::bytes);
#endif
'''


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def generate(dst):
    origin.fixture(dst)
    tap = (dst/'stage218.inc').read_text().split('struct Tap\n')[1].split('\n};', 1)[0]
    probe = (dst/'probe.cpp').read_text()
    control = 'void capture223(VkImage,VkImage,bool);'
    probe = once(probe, control, control+'\nbool dualSelected223();')
    line = 'look::Constants lc = look::make_constants(shaping, lf);'
    (dst/'probe.cpp').write_text(once(probe, line, line+'\n        if (dualSelected223()) lc.flags |= 256u;'))
    s = (dst/'trained.cpp').read_text()
    intro = 'constexpr unsigned W=320,H=320;\nstruct Tap\n'+tap+'\n};\n'
    intro += origin.TAPS.split('Stage* shared223;')[1]
    intro += '\nbool dualSelected223() { return opts.LemmyDualHalo.v; }\n'
    s = once(s, '#include <fstream>', '#include <fstream>\n'+origin.PRE+'\n'+intro)
    setup = (dst/'stage218.inc').read_text().split('{ MochizukiNrControls c {};')[1].split('} stage.set(s);')[0]
    s = once(s, '    Stage stage(gpu,cfg);', '''
    const unsigned profile=std::stoul(std::getenv("WAVE_PROFILE"));
    const bool dual=std::string(std::getenv("WAVE_DUAL"))=="1";
    opts.LemmyLookProfile.v=profile;
    opts.LemmyDualHalo.v=dual;
    require(rt.network_steps()==153 && rt.model_width()==320 && rt.model_height()==320,"graph size");
    { MochizukiNrControls c {};''' + setup + '''
    }
    Stage stage(gpu,cfg);
#ifdef CAPTURE
    Tap inputs(gpu), answers(gpu), output(gpu);
    unsigned slots[2]{};
    stages=&output;
    std::ofstream dump("stages.bin",std::ios::binary);
    dump.exceptions(std::ios::failbit|std::ios::badbit);
#endif''')
    left = s.index('            const bool stripe=')
    s = s[:left]+SCENE+s[s.index('            std::memcpy(motion.',left):]
    s = once(s, '            const auto result=rt.record_engine(gpu.cmd,e,controls);', '''
            require(calls<2 && reset==f.reset,"slot/reset");
#ifdef CAPTURE
            slots[calls]=pass;
            inputs.take(calls,p.image);
#endif
            const auto result=rt.record_engine(gpu.cmd,e,controls);
            require(result.frame.network_dispatches==153,"missing dispatch");
#ifdef CAPTURE
            answers.take(calls,n.image);
#endif''')
    s = once(s, '        stage.record(gpu.cmd,f,net);', '        auto ran=stage.record(gpu.cmd,f,net);')
    s = once(s, '        finish(colour);','        finish(colour);'+SAVE)
    (dst/'wave.cpp').write_text(s)


def build(lab, prior):
    # Import only the stock CPU host helpers. All product sources point to this checkout.
    mochi=prior/'arastirma/sade-v4/mochi'
    for file,digest in {
        'build.py':'bab8e62fe5260d91b8cf0c9cfc71fa657c83f102a4a33fe203b859139d8fc301',
        'cpu_host.py':'2bd00998c550d8f65590ca42278717aa8f5430ec871ac60ba8ed754ebbe7b91a',
        '../real/trained.cpp':'3cdfa7193eca8f9b3d53e8d2593db829965fd4103b32a634732e2cf54a8a07c4',
        '../real/wave32.comp':'33b9eb9b8aa7b37c0428459435c60811c4f5abbb7060cb425de61d43b3d6493c',
    }.items():
        check(sha((mochi/file).read_bytes())==digest,'changed V3 host '+file)
    sys.path.insert(0,str(mochi))
    import build as b
    import cpu_host
    b.REPO, b.CORE, b.RUNTIME = BASE, CORE, BASE/'tools/build-mochizuki-runtime.cmd'
    b.SOURCES = (b.SOURCES[0], *(CORE/x.name for x in b.SOURCES[1:]))
    b.SHADERS = (*(CORE/x.name for x in b.SHADERS[:2]), b.SHADERS[-1])
    data = lab/'data'
    zip_path = Path(os.environ['LEMMY_222_ZIP'])
    check(b.sha(zip_path)==PACKAGE, 'package')
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if name.startswith(('dlssnr-amd/shaders/', 'dlssnr-amd/shaders-rdna2/','dlssnr-amd/shaders-rdna2-int8/')) or name=='dlssnr-amd/dlssnr.bin':
                z.extract(name, data)
    amd = data/'dlssnr-amd'
    shaders = amd/'shaders/renodx'
    check(b.sha(amd/'dlssnr.bin')==SILVER,'standard Silver required')
    for file,pin in zip(b.PAIR,b.PAIRS['v3'][1:],strict=True):
        check(b.sha(shaders/file)==pin,'V3')
    src = lab/'large/build'
    src.mkdir(parents=True)
    cpu_host.stage(src)
    for shader in b.SHADERS:
        args = ['glslangValidator','--target-env','vulkan1.3','--vn','mz_'+shader.stem,'-o',src/(shader.stem+'.h'),shader]
        subprocess.run(args+(['--target-env','spirv1.5'] if shader.stem=='wave32' else []), check=True)
    generate(src)
    flags = [v.replace(str(CORE),str(src/'core')) for v in b.compile_args(src)[:-4]]+['-I'+str(BASE)]
    def compile_one(file):
        obj = src/(file.stem+'.o')
        subprocess.run([*flags, '-c',file,'-o',obj],check=True)
        return obj
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        common = list(pool.map(compile_one,[src/'core/nr_runtime.cpp',src/'core/nr_native_plan.cpp']))
    for name,cap in [('control',False),('trained',True)]:
        core = src/'probe.cpp' if cap else src/'core/nr_renodx.cpp'
        subprocess.run([*flags,*(['-DCAPTURE'] if cap else []),src/'wave.cpp',core,*common,
                        '-pthread','-ldl','-l:libvulkan.so.1','-o',src/name],check=True)
    from model_side223 import compile_look
    shutil.copytree(shaders,lab/'spv')
    program=compile_look(lab,repair=True)
    check(program['candidate']==FROZEN and program['original']==b.sha(shaders/'renodx_look_compose.spv'),'wrong frozen trial')
    # Container checkout ownership may differ from the compiler user. Limit Git
    # to this checkout for this read only, and verify the event SHA separately.
    import bands223
    shared=lab/'preband'
    shutil.copytree(shaders,shared/'spv')
    pair=bands223.build(shared)
    check(pair['candidate']==bands223.LOCKED and len(pair['candidate'])==2,'different pre-band program')
    head=subprocess.check_output(['git','-c','safe.directory='+str(BASE),'rev-parse','HEAD'],
                                 cwd=BASE,text=True).strip()
    check(head==os.environ.get('GITHUB_SHA',head),'event or checkout has moved')
    info = {'source':head,'preband':pair,
            'host_source':PIN, 'package':PACKAGE,'standard_silver':SILVER,'look':program,
            'version':subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
            'build':{p.name:b.sha(p) for p in [Path(__file__),src/'wave.cpp',src/'probe.cpp',src/'trained',
                                             src/'control',*b.SOURCES,*[shaders/f for f in b.PAIR]]}}
    (lab/'build.json').write_text(json.dumps(info,indent=2)+'\n')


def run(lab):
    check(os.environ['VK_INSTANCE_LAYERS']=='VK_LAYER_KHRONOS_validation' and
          os.environ['VK_LAYER_ENABLES']=='VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT' and
          Path(os.environ['VK_DRIVER_FILES']).resolve()==lab/'range/icd.json' and
          not any(k.startswith(('NR_IL_', 'SADE_', 'MOCHI_')) for k in os.environ), 'incorrect environment')
    src=lab/'large/build'
    out=lab/'result'
    out.mkdir()
    failures=[]
    shutil.copyfile(lab/'build.json',out/'build.json')
    shutil.copyfile(next((lab/'large').glob('wave-*/verified.json')),out/'verified.json')
    for power in (2,3):
        for profile in (0,2):
            for mode in ROUTES:
                key=f'{power}-{profile}-{mode}'
                shaders=lab/{'trial':'candidate','bands':'preband/candidate'}.get(mode,'spv')
                def execute(attempt):
                    stem=out/(key+'-'+attempt)
                    exe=src/('control' if attempt=='plain' else 'trained')
                    work=lab/stem.name
                    work.mkdir()
                    env=dict(os.environ, WAVE_PROFILE=str(profile),WAVE_DUAL=str(int(mode!='off')),
                             SADE_STRENGTH=str(power), SADE_RGBA=str(stem.with_suffix('.rgba')))
                    proc=subprocess.run([exe,lab/'data',shaders,'silver','4'],cwd=work,env=env,timeout=900,
                                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                    log=proc.stdout
                    if proc.returncode or re.search('Validation Error|Validation Warning|VUID-|SYNC-HAZARD|UNSUPPORTED|FAIL:',log):
                        print(log[-4500:], flush=True)
                        raise ValueError(('run',key,attempt,proc.returncode))
                    check('model=Silver steps=153 extent=320x320' in log and log.count('TRAINED_SMOKE_PASS')==1
                          and f'Sade slot=3 strength={power}' in log and 'measured subgroup=32 subgroups=1 shuffle-mask=ffffffff' in log,'model')
                    for t in range(4):
                        n=1+(t==0)
                        check(log.count(f'frame={t} calls={n} dispatches={153*n} cumulative_history={t} ')==1,'frame')
                    stem.with_suffix('.txt').write_text('\n'.join(x for x in log.splitlines() if x.startswith(
                        ('model=', 'Sade slot=', 'measured subgroup=', 'frame=', 'TRAINED_SMOKE_PASS', 'CPU_ONLY ')))+'\n')
                    if attempt!='plain':
                        shutil.move(work/'stages.bin',stem.with_suffix('.bin'))
                with concurrent.futures.ThreadPoolExecutor(2) as pool:
                    starts=['a','b']+(['plain'] if mode in ('off','dual') else [])
                    trials=[pool.submit(execute,label) for label in starts]
                    for label,trial in zip(starts,trials,strict=True):
                        try:
                            trial.result()
                        except Exception as error:
                            print('Execution failed',key,label,repr(error),flush=True)
                            failures.append([key,label,type(error).__name__])
                print('captures complete', key, flush=True)
    check(not failures, failures)
    analyze(out)


def frames(blob,rgba):
    stream=io.BytesIO(blob)
    def image():
        pix=np.frombuffer(stream.read(320*320*8),'<f2').reshape(320,320,4)
        check(np.isfinite(pix).all(),'nonfinite pixels')
        return pix
    for t,u in enumerate(np.frombuffer(rgba,'u1').reshape(4,320,320,4)):
        check(np.all(u[...,3]==255),'output alpha')
        y,x=np.indices((320,320))
        f=np.repeat(np.where(x<np.where(y<160,160,144+t*8),40,150)[...,None],3,axis=2).astype('u1')
        f[160:192,80:82]=(245,210,100)
        row={'input':f}
        for k in ([0,1] if not t else [t%2]):
            check(stream.read(1)==bytes([k]),'slot')
            row[f'P{k}']=image()
            row[f'A{k}']=image()
        row['Sade']=image()
        row['look']=image()
        row['SDR']=u
        yield t,row
    check(not stream.read(),'extra frames')


def analyze(out):
    build_id=json.loads((out/'build.json').read_bytes())
    check(build_id['package']==PACKAGE and build_id['standard_silver']==SILVER and
          build_id['look']['candidate']==FROZEN and build_id['host_source']==PIN,'build')
    import bands223
    first=build_id['build']['wave223.py']==ORIGINAL_TOOL
    if first:
        check('preband' not in build_id,'unexpected shader on initial capture')
    else:
        check(build_id['build']['wave223.py']==sha(Path(__file__).read_bytes())
              and build_id['preband']['candidate']==bands223.LOCKED and len(bands223.LOCKED)==2,'unregistered tool')
    routes=ROUTES[:-1] if first else ROUTES
    ids, hashes, edge, changes, graphs, guides = {}, {}, [], [], [], {}
    for power in (2,3):
        for profile in (0,2):
            for mode in routes:
                key=f'{power}-{profile}-{mode}'
                def read(attempt,ext):
                    name=f'{key}-{attempt}.{ext}'
                    raw=(out/name).read_bytes()
                    hashes[name]=sha(raw)
                    return raw
                blob=read('a','bin')
                rgba=read('a','rgba')
                check(blob==read('b','bin') and rgba==read('b','rgba'),'independent runs disagree')
                if mode in ('off','dual'):
                    check(rgba==read('plain','rgba'),'capture changed output')
                if mode=='dual':
                    base=np.frombuffer(rgba,'u1').reshape(4,320,320,4)
                for t, row in frames(blob,rgba):
                    if mode!='off':
                        guide=row['look'][...,3].tobytes()
                        check(guides.setdefault((power,profile,t),guide)==guide,'look guide drift')
                    if mode in ('trial','bands'):
                        diff=np.any(row['SDR']!=base[t],axis=-1)
                        y,x=np.indices(diff.shape)
                        boundary=np.where(y<160,160,144+t*8)
                        changes.append([power,profile,t,int(diff.sum()),int(diff[160:192,80:82].sum()),
                                        int(diff[(x<boundary-16)|(x>=boundary+16)].sum())]+([] if first else [mode]))
                    for plane,px in row.items():
                        if plane not in ('SDR','look'):
                            ident=(plane,t,power if plane=='Sade' else 0)
                            digest=sha(px.tobytes())
                            check(ids.setdefault(ident,digest)==digest, ('unintended edit',key,ident))
                        if plane=='look' and profile==0 and mode=='off':
                            check(np.array_equal(px.view('<u2'),row['Sade'].view('<u2')),'off')
                        luma=px[...,:3].astype('d')@WEIGHTS
                        for scene,rows,center in [('still',slice(32,128),160),('moving',slice(208,288),144+t*8)]:
                            data=luma[rows]
                            prefix=[key,t,scene,plane]
                            graphs.append(prefix+data[:,center-80:center+80].mean(0).tolist())
                            for side,zone,ref in [('left',data[:,center-16:center],data[:,center-80:center-48]),
                                                  ('right',data[:,center:center+16],data[:,center+48:center+80])]:
                                level=np.median(ref,axis=1,keepdims=True)
                                delta=zone-level
                                peak=np.unravel_index(int(delta.argmax()),delta.shape)
                                edge.append(prefix+[side,float(level.mean()),float(np.maximum(delta,0).sum()),
                                      float(-np.minimum(delta,0).sum()),float(delta.max()),float(delta.min()),
                                      int(peak[0])+rows.start,center+int(peak[1])-(16 if side=='left' else 0)])
    for name, header, table in [
        ('edges','setting frame scene stage side far H D maximum minimum y x'.split(),edge),
        ('profile','setting frame scene stage'.split()+list(range(-80,80)),graphs),
        ('changes','power profile frame changed light outside'.split()+([] if first else ['mode']),changes)]:
        with (out/(name+'.csv')).open('w',newline='') as stream:
            writer=csv.writer(stream,lineterminator='\n')
            writer.writerow(header)
            writer.writerows(table)
    runs=32 if first else 40
    report=dict(files=hashes, source=build_id, independent_repeats=2, runs=runs, frames=runs*4, network_calls=runs*5,
                changed=sum(x[3] for x in changes), light=sum(x[4] for x in changes), outside=sum(x[5] for x in changes),
                description='CPU Wave32, standard Silver, synthetic frames. No quality or device approval.')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS duplicate captures, unchanged control, slot inputs and answers, Sade and alpha',len(edge),
          'measurements. Trial changes',report['changed'], 'outside',report['outside'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('task',choices=('build','run','analyze'))
    parser.add_argument('lab',type=lambda x:Path(x).resolve())
    parser.add_argument('--prior',type=lambda x:Path(x).resolve())
    args=parser.parse_args()
    if args.task=='build':
        build(args.lab,args.prior)
    elif args.task=='run':
        run(args.lab)
    else:
        analyze(args.lab)
