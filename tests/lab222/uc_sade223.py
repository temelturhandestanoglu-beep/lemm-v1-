"""Compare isolated Vulkan captures of the pinned 2.1.20, 2.1.22 and candidate trees. No live installation, download or publication."""
import contextlib
import csv
import hashlib
import io
from itertools import combinations
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import paired_rgba as paired

REVS = {
    '220':'ad0e36ff6a0ab158e46c557c46843413590fe635',
    '222':'63312fbb6eed0e4ce8f803119dc171c88f5ac9be',
    'K2':'8bfa168d8acf5b718d45518c34f2af0e6d537dc6',
    'decimal':'0e74f6b4db67ad4d3da3d26c06ded44b0e2b7ca2',
    'candidate':'b64ff7e7d757c909777ff1fbbe7dd963bfae00fc',
}
FULL = {
    '220':(425753596,'1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'),
    '222':(392057798,'5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759')
}
MODELS = {
    'dlssnr.bin':'2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'dlssnr-small.bin':'7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
}
GENERATED = ['b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649',
             'd0e0a91cb3b399dbc006805b4a17ec63141d27f71922a031383c9909216d2829']
CORE = 'third_party/mochizuki/windows/src/core'
SHADERS = 'third_party/mochizuki/windows/shaders'
RUNTIME = 'OptiScaler/dlssnr/backend/mochizuki_runtime'
BUILD = 'tools/build-mochizuki-renodx.py'
SPV = 'dlssnr-amd/shaders/renodx/'
APP = 'tests/lemmylevni2/'
PLAN = ['tests/'+name for name in ('sade217.cpp','fast217.cpp','fast217.comp','reno_gpu216_vk.cpp',
                                   'compare218.sh','compare218.inc')]
COMMON = [CORE,SHADERS,BUILD,'tools/rdna4_219.tsv',*PLAN]
EXTRA = ['OptiScaler/dlssnr','OptiScaler/Config.cpp',APP]
W,H = 128,72


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(['git',*args],cwd=paired.root)


def command(folder, *cmd):
    proc = subprocess.run(cmd,cwd=folder,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if proc.returncode or re.search('Validation Error|VUID-|SYNC-HAZARD',proc.stdout):
        raise RuntimeError(proc.stdout[-3500:])
    return proc.stdout


def tree(tmp, tag):
    target = tmp/tag
    target.mkdir()
    archive = tmp/(tag+'.tar')
    with archive.open('wb') as stream:
        subprocess.run(['git','archive',REVS[tag],'--',*COMMON,*EXTRA],cwd=paired.root,stdout=stream,check=True)
    command(target,'tar','-xf',archive)
    return target


def compile_stage(folder):
    # Use paired_rgba's four-channel fixture transform on the snapshot's own sources.
    stage = (folder/'tests/sade217.cpp').read_text().split('\nint main(')[0]+'\n'
    stage = paired.one(stage,'rgb.insert(rgb.end(), p, p + 3);','rgb.insert(rgb.end(), p, p + 4);')
    stage = paired.one(stage,'        out.shown.emplace_back();','''        for (unsigned y = 0; y < H; ++y)
            for (unsigned x = 0; x < W; ++x)
                colour.mapped[y * colour.pitch + x * 4 + 3] = uint8_t(x * 13 + y * 29 + i);
        out.shown.emplace_back();''')
    (folder/'stage218.inc').write_text(stage)
    (folder/'fast217_fixture.inc').write_text(
        re.sub('^int main\\(', 'int fast217Main(',(folder/'tests/fast217.cpp').read_text(),flags=re.M))
    (folder/'compare.inc').write_text(
        paired.one((folder/'tests/compare218.inc').read_text(),'{ 2.f, 3.f }','{ 1.f, 2.f, 3.f }'))
    command(folder,os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread',
            '-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),'-I'+CORE,'-I.','-Itests',
            '-x','c++','compare.inc',CORE+'/nr_renodx.cpp','-l:libvulkan.so.1','-o','check')
    command(folder,sys.executable,'-IB','-c','''
from pathlib import Path
import importlib.util,sys
spec=importlib.util.spec_from_file_location('engine','tools/build-mochizuki-renodx.py')
build=importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
build.slangc=lambda _:Path(sys.argv[1])
build.main('third_party/mochizuki','spv','scratch',sys.argv[2])
''',shutil.which('slangc'),shutil.which('glslangValidator'))
    command(folder,'glslangValidator','-V','--target-env','vulkan1.3','tests/fast217.comp','-o','net.spv')
    return {name:digest(folder/name) for name in ['check','net.spv','stage218.inc','fast217_fixture.inc','compare.inc']}


def record(folder, shader_path, variant):
    runs = []
    path = folder/(variant+'.bin')
    for _ in range(2):
        output = command(folder,'./check','net.spv',str(shader_path),path,'Sade')
        require('Sade: 720 frames, actual RenoDX, deterministic network stand-in' in output, 'incomplete clip')
        runs.append(digest(path))
        print(folder.name,variant,len(runs),runs[-1],flush=True)
    require(runs[0]==runs[1], 'non-repeatable stage')
    return dict(runs=runs, log=output.splitlines(), size=path.stat().st_size)


def clear_environment():
    for name in list(os.environ):
        if name.startswith('NR_'):
            del os.environ[name]
    os.environ['NR_RDX_DIRECT_READBACK']='1'


def prepare_zip(archive, tmp, tag, manifest):
    expected_size, sha256 = FULL[tag]
    require(archive.stat().st_size==expected_size and digest(archive)==sha256, 'wrong full ZIP '+tag)
    expected = {path:d for d,path in [line.split('\t') for line in manifest.read_text().splitlines()]}
    require(len(expected)==232,'RDNA4 manifest count')
    expected.update({'dlssnr-amd/'+n:h for n,h in MODELS.items()})
    target = tmp/('pack'+tag)
    target.mkdir()
    with ZipFile(archive) as z:
        shaders = [k for k in z.namelist() if k.startswith(SPV) and k.endswith('.spv')]
        require(len(shaders)==42 and len(set(shaders))==42, 'wrong shader count')
        shaders.append(SPV+'RenoDX-LICENSE.txt')
        inputs = {}
        for key in sorted(list(expected)+shaders):
            require(z.namelist().count(key)==1 and Path(key).is_relative_to('dlssnr-amd') and
                    '..' not in Path(key).parts, 'unexpected ZIP path')
            out = target/key
            out.parent.mkdir(parents=True,exist_ok=True)
            with z.open(key) as src, out.open('wb') as dest:
                shutil.copyfileobj(src,dest)
            inputs[key] = digest(out)
            if key in expected:
                require(inputs[key]==expected[key], 'input hash '+key)
        binaries = {name:sha(z.read(name)) for name in ['MochizukiNrRuntime.dll','OptiScaler.dll']}
    return dict(zip=sha256,bytes=expected_size,inputs=inputs,binaries=binaries)


def preflight(folder,pack):
    lines = command(folder,sys.executable,'-IB',APP+'rdna4_219.py',pack,pack/'dlssnr-amd').splitlines()
    require('PASS 320 INI / UI cases' in '\n'.join(lines) and
            all(any(line.startswith('PASS '+k+' generated/cached') for line in lines) for k in GENERATED),
            'base models or corrupt input controls unverified')
    return lines


def switches(folder):
    lines = command(folder,sys.executable,'-IB',APP+'rdna4_modes219.py').splitlines()
    require(any('400 switches, 800 frames OK' in l for l in lines),'network replacement incomplete')
    return lines


def power_switches(folder):
    # Extra simulated CPU switches. Preserve the snapshot's original matrix as a separate check.
    code = (folder/APP/'rdna4_modes219.py').read_text()
    code = paired.one(code,'for (Mode mode : {Sade, Real2, Real3, Extrapolation}) {',
                       'for (float power : {1.f,2.f,3.f}) { const Mode mode=Sade;')
    code = paired.one(code,'        Config cfg;','        Config cfg; cfg.MochizukiRenoFastStrength.v = power;')
    line = '            Settings reno=settings(c);'
    code = paired.one(code,line,line+'''
            assert(c.reno_fast_strength==power && c.reno_fast_sade==3 && c.reno_fast_method==4);
            assert(reno.fast_strength==power && reno.fast_sade==3 && reno.fast_method==0);
            assert(reno.fast_interleaved_passes==2 && reno.fast_interleaved_preset==2);''')
    code = paired.one(code,'Sade/Real 2/Real 3/Extrapolation, graph history gate: 400 switches, 800 frames OK',
                       'Sade V3 1,2,3, Quality layers=0, 300 switches, 600 frames OK')
    probe = folder/APP/'sade_power_test.py'
    probe.write_text(code)
    log = command(folder,sys.executable,'-IB',probe)
    require('300 switches, 600 frames OK' in log,'power switch incomplete')
    return dict(script=digest(probe),log=log.splitlines())


TRACE = """
} // outside the fixture's unnamed namespace
Tap *inc223, *history223;
std::ofstream state223;
uint8_t meta223[10];
void push223(unsigned slot, float delta, bool active, bool guide) {
    require(active && slot<2 && meta223[0]<2 && delta==float(meta223[9])-2.f,"wrong Sade dispatch");
    meta223[1+meta223[0]++] = uint8_t(slot);
    meta223[3] = uint8_t(delta+2.f);
    meta223[4] = uint8_t(guide);
}
void prior223(VkImage prior) {
    require(!meta223[5],"history read twice");
    meta223[5]=1;
    history223->take(0,prior);
}
void increments223(VkImage a, VkImage b) {
    require(!meta223[6],"increment read twice");
    meta223[6]=1;
    inc223->take(0,a);
    inc223->take(1,b);
}
namespace {
"""


def trace(folder):
    # Separate observation build. Keep the RGBA byte stream unchanged.
    host = (folder/CORE/'nr_renodx.cpp').read_text()
    host = paired.one(host,'#include <algorithm>', '''#include <algorithm>
void push223(unsigned,float,bool,bool);
void prior223(VkImage);
void increments223(VkImage,VkImage);''')
    dispatch = '                m.dispatch(cmd, program, set_of(program, v), &ip, sizeof ip,'
    host = paired.one(host,dispatch,'''                if (ip.mode==1u) push223(ip.slot,ip.strength_delta,
                    sade && program==il_display && s.fast_sade==3u && ip.n==2u, depth_view!=VK_NULL_HANDLE);
'''+dispatch)
    anchor = '                m.network_motion = il_fresh_history ?'
    host = paired.one(host,anchor,'                if (sade && il_fresh_history) prior223(m.il_hist.handle);\n'+anchor)
    anchor = '            m.facts.il_depth_used = il_moved && paired'
    host = paired.one(host,anchor,'''            if (sade) increments223(m.il_inc[m.il_cur][0].handle,m.il_inc[m.il_cur][1].handle);
'''+anchor)
    (folder/'observed.cpp').write_text(host)
    stage = (folder/'stage218.inc').read_text()
    stage = paired.one(stage,'// Frames [first, last)',TRACE+'// Frames [first, last)')
    stage = paired.one(stage,'    Played out;', '''    Played out;
    Tap increments(gpu),prior(gpu);
    inc223=&increments;
    history223=&prior;''')
    anchor = '        unsigned calls = 0;'
    stage = paired.one(stage,anchor,anchor+'''
        std::memset(meta223,0,sizeof meta223);
        meta223[9]=uint8_t(now.strength);''')
    stage = paired.one(stage,'tap.take(calls++, p.image);','meta223[7+calls]=uint8_t(pass); tap.take(calls++, p.image);')
    anchor = 'vkCmdCopyImageToBuffer(gpu.cmd, image, VK_IMAGE_LAYOUT_GENERAL, buffer[call], 1, &c);'
    stage = paired.one(stage,anchor,anchor+'''
        b.srcAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
        b.dstAccessMask = rw;
        vkCmdPipelineBarrier(gpu.cmd, transfer, all, 0, 1, &b, 0, nullptr, 0, nullptr);''')
    stage = paired.one(stage,'        out.inputs.emplace_back();','''        auto put223=[](const void* p,size_t n) {state223.write(static_cast<const char*>(p),n);};
        put223(meta223,sizeof meta223);
        if(meta223[5]) put223(prior.mapped[0],Tap::bytes);
        if(meta223[6]) for(auto* p:increments.mapped) put223(p,Tap::bytes);
        out.inputs.emplace_back();''')
    (folder/'observed.inc').write_text(stage)
    test = paired.one((folder/'compare.inc').read_text(),'#include "stage218.inc"','#include "observed.inc"')
    test = paired.one(test,'    Gpu gpu;', '''    state223.exceptions(std::ios::failbit|std::ios::badbit);
    state223.open("state.bin",std::ios::binary);
    Gpu gpu;''')
    test = paired.one(test,'    stream.close();','    stream.close(); state223.close();')
    (folder/'trace.cpp').write_text(test)
    command(folder,os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread',
            '-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),'-I'+CORE,'-I.','-Itests',
            'trace.cpp','observed.cpp','-l:libvulkan.so.1','-o','trace')
    output = command(folder,'./trace','net.spv',str(folder/'spv'),'observed.bin','Sade')
    require('Sade: 720 frames' in output,'incomplete trace')
    return {n:digest(folder/n) for n in ['trace','observed.cpp','trace.cpp','observed.inc','observed.bin','state.bin']}


def table(path, rows):
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def inspect_streams(folder,out):
    import numpy as np
    y,x = np.ogrid[:H,:W]
    frames,segments,channels = [],[],[]
    with (folder/'source.bin').open('rb') as stream,(folder/'state.bin').open('rb') as state:
        def plane(f):
            data = f.read(W*H*8)
            require(len(data)==W*H*8 and np.isfinite(np.frombuffer(data,dtype='<f2')).all(),
                    'truncated or non-finite RGBA16F plane')
            return data
        for power in (1,2,3):
            for setup,count in [('base',72),('loss',72),('grade',72),('light',12),('running',12)]:
                def motion(t):
                    return setup!='loss' or t%12 not in (2,5,6,8,9,10)
                group = dict(power=power,setup=setup,frames=count,sade3=0,fallback=0,network=0,restarts=0,
                             depth_bound=0,history=0,increments=0)
                hashes = {k:hashlib.sha256() for k in ['inputs','rgba','history','increment0','increment1']}
                for t in range(count):
                    key = f'{power}/{setup}/{t}'
                    active = motion(t)
                    restart = t%12==0 or t==66 or (active and not motion(t-1))
                    calls,version = stream.read(2)
                    require(calls==1+int(active and restart) and version==(3 if active else 0),key+' path')
                    slots = [0]
                    if active:
                        if restart:
                            slots = [0,1]
                            slot = 1
                        else:
                            slots = [slot]
                            slot ^= 1
                    flags,inputs = [],[]
                    for i in range(calls):
                        flags.append(stream.read(1)[0])
                        inputs.append(plane(stream))
                    require(flags==[int(restart)]*calls,key+' restart')
                    rgba = stream.read(W*H*4)
                    require(len(rgba)==W*H*4 and rgba[3::4]==(x*13+y*29+t).astype('u1').tobytes(),key+' alpha')
                    meta = state.read(10)
                    display = slots if active else []
                    bound = int(active and power==3 and setup in ('loss','grade','running'))
                    consumed = int(active and not restart)
                    expected = [len(display),*(display+[0,0])[:2],power if active else 0,bound,consumed,
                                int(active),*(slots+[0])[:2],power]
                    require(list(meta)==expected,f'{key} state {list(meta)} expected {expected}')
                    data = dict(inputs=b''.join(inputs),rgba=rgba,history=plane(state) if consumed else b'',
                                increment0=plane(state) if active else b'',increment1=plane(state) if active else b'')
                    for name,content in data.items():
                        hashes[name].update(content)
                    record = {}
                    for tex in ['increment0','increment1']:
                        pixels = np.frombuffer(data[tex],'<u2').reshape(-1,4)
                        record[tex+'_rgb'] = sha(pixels[:,:3].tobytes())
                        record[tex+'_w'] = sha(pixels[:,3].tobytes())
                    channels.append(record)
                    group['sade3'] += int(active)
                    group['fallback'] += int(not active)
                    group['network'] += calls
                    group['restarts'] += sum(flags)
                    group['depth_bound'] += bound
                    group['history'] += consumed
                    group['increments'] += 2*int(active)
                    frames.append(dict(power=power,setup=setup,frame=t,version=version,calls=calls,
                                       reset='|'.join(map(str,flags)),network_slots='|'.join(map(str,meta[7:7+calls])),
                                       display_slots='|'.join(map(str,meta[1:1+meta[0]])),
                                       display_power=meta[3] or '',depth_bound=bound,
                                       **{k:sha(v) if v else '' for k,v in data.items()}))
                segments.append({**group,**{k+'_sha256':v.hexdigest() for k,v in hashes.items()}})
        require(not stream.read(1) and not state.read(1) and len(frames)==720,'extra or missing frames')
    # Positive control. A test that ignores power could report identical output on every build.
    changed = {}
    for lo,hi in [(1,2),(2,3),(1,3)]:
        pairs = list(zip(frames[240*(lo-1):240*lo],frames[240*(hi-1):240*hi],strict=True))
        delta = {key:sum(a[key]!=b[key] for a,b in pairs if a['version']==3)
                 for key in ['inputs','rgba','history','increment0','increment1']}
        for key in channels[0]:
            delta[key] = sum(channels[i+240*(lo-1)][key]!=channels[i+240*(hi-1)][key]
                             for i in range(240) if frames[i]['version']==3)
        require(delta['rgba']==204,'missing power response in Sade')
        require(not any(delta[k] for k in ['inputs','history','increment0_rgb','increment1_rgb']),
                'power reached a network input or changed its RGB state')
        changed[f'{lo}-{hi}'] = delta
    table(out/'frames.csv',frames)
    table(out/'segments.csv',segments)
    return changed


def negative_controls(folder):
    # The first real frame has two network calls. Each damaged prefix must fail
    # at the injected fault, not just when the parser runs out of bytes.
    size = W*H*8
    with (folder/'source.bin').open('rb') as f:
        frame = f.read(4+2*size+W*H*4)
    with (folder/'state.bin').open('rb') as f:
        state = f.read(10+2*size)
    failures = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for fault,kind,index,bad,reason in [
                ('version',0,1,b'\0','path'), ('reset',0,2,b'\0','restart'),
                ('nan',0,3,b'\x00\x7e','non-finite'),('alpha',0,4+2*size+3,b'\xff','alpha'),
                ('slot',1,7,b'\x01','state'),('power',1,3,b'\x03','state'),
                ('inc_inf',1,10,b'\x00\x7c','non-finite')]:
            both = [bytearray(frame),bytearray(state)]
            both[kind][index:index+len(bad)] = bad
            for name,data in zip(['source.bin','state.bin'],both):
                (tmp/name).write_bytes(data)
            try:
                inspect_streams(tmp,tmp)
            except ValueError as e:
                require(reason in str(e),'wrong rejection '+fault)
                failures[fault] = str(e)
            else:
                raise ValueError('accepted mutation '+fault)
    return failures


# Query the actual loader with the product architecture detector and ACO gate.
GATE = r"""#include "nr_gpu_arch.hpp"
#include "nr_pipeline_binary.hpp"
int main(int argc,char **argv) {
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_3;
    VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ci.pApplicationInfo = &app;
    VkInstance instance{};
    if (argc!=2 || vkCreateInstance(&ci,nullptr,&instance)!=VK_SUCCESS) return 1;
    uint32_t count{};
    if (vkEnumeratePhysicalDevices(instance,&count,nullptr)!=VK_SUCCESS || count!=1) return 2;
    VkPhysicalDevice dev{};
    if (vkEnumeratePhysicalDevices(instance,&count,&dev)!=VK_SUCCESS) return 3;
    VkPhysicalDeviceDriverProperties driver{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
    VkPhysicalDeviceProperties2 props{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,&driver};
    vkGetPhysicalDeviceProperties2(dev,&props);
    std::string why;
    const auto architecture=nr::arch::of(dev,&why);
    nr::binary::configure(argv[1],{},"",{});
    VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    std::vector<const char*> extensions;
    nr::binary::Features feature;
    feature.prepare(dev,dc,extensions);
    std::printf("driver=%s id=%s arch=%s (%s) ACO=%d reason=%s\n",
        driver.driverInfo,props.properties.deviceName,nr::arch::name(architecture),why.c_str(),
        int(feature.active),nr::binary::disabled_why().c_str());
    vkDestroyInstance(instance,nullptr);
}
"""


def device_check(folder,pack):
    (folder/'gate.cpp').write_text(GATE)
    command(folder,os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread',
            '-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),'-I'+CORE,
            'gate.cpp','-l:libvulkan.so.1','-o','gate')
    log = command(folder,'./gate',pack/'dlssnr-amd/aco')
    require(' ACO=' in log,'no ACO gate result')
    return dict(executable=digest(folder/'gate'),log=log.splitlines())


def metadata(tmp):
    common = [*COMMON,RUNTIME+'/Rdna4Files.inc']
    changes = ['OptiScaler/dlssnr','OptiScaler/Config.cpp','OptiScaler/Config.h','OptiScaler/PassStrengthIni.h',
               'OptiScaler/low_latency','OptiScaler/menu/menu_common.cpp','OptiScaler/menu/menu_overlay_gl.cpp',
               APP+'rdna4_219.py',APP+'rdna4_modes219.py']
    hashes,functions,deltas = {},{},{}
    for tag,rev in REVS.items():
        git('diff','--exit-code',REVS['220'],rev,'--',*common)
        hashes[tag] = {p:git('rev-parse',rev+':'+p).decode().strip() for p in common}
        host = (tmp/tag/RUNTIME/'MochizukiNrRuntime.cpp').read_bytes()
        functions[tag] = {}
        for key,start in [('MakeWeights',b'static bool MakeWeights('),('PrepareRdna4',b'static int PrepareRdna4(')]:
            require(host.count(start)==1,'ambiguous cut '+key)
            begin = host.index(start)
            functions[tag][key] = sha(host[begin:host.index(b'\n}\n',begin)+3])
        require(functions[tag]==functions['220'],'changed preparation '+tag)
    for a,b in [('220','222'),('222','K2'),('K2','decimal'),('decimal','candidate')]:
        deltas[a+'-'+b] = git('diff','--name-status',REVS[a],REVS[b],'--',*changes).decode().splitlines()
    git('diff','--exit-code',REVS['222'],REVS['candidate'],'--','OptiScaler/dlssnr')
    reference = digest(Path(paired.__file__))
    require(reference==sha(git('show',REVS['K2']+':tests/lab222/paired_rgba.py')),'unexpected paired_rgba helper')
    return dict(revisions=REVS,git_objects=hashes,sha256=functions,deltas=deltas,paired_rgba=reference,
                script=digest(Path(__file__)),python=sys.version.split()[0],
                compiler=command(tmp,os.environ.get('CXX','g++'),'--version').splitlines()[0],
                slangc=command(tmp,'slangc','-version').strip(),
                glslang=command(tmp,'glslangValidator','--version').splitlines()[0],
                environment={k:os.environ.get(k) for k in ['LP_NUM_THREADS','VK_INSTANCE_LAYERS','VK_LAYER_ENABLES',
                                                           'NR_RDX_DIRECT_READBACK']})


def read_json(path):
    return json.loads(path.read_text())


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')


def summary(tmp,out):
    out.mkdir(parents=True,exist_ok=True)
    pins = metadata(tmp)
    packages = {tag:read_json(tmp/('pack'+tag+'.json')) for tag in FULL}
    manifest = packages['220']['inputs']
    for tag,pack in packages.items():
        require(manifest==pack.pop('inputs') and len(manifest)==277,'pack differs '+tag)
        require(all(digest(tmp/('pack'+tag)/k)==h for k,h in manifest.items()),'asset changed '+tag)
    (out/'manifest.sha256').write_text(''.join(h+'  '+k+'\n' for k,h in manifest.items()))
    expected = {name[len(SPV):]:h for name,h in manifest.items() if name.startswith(SPV) and name.endswith('.spv')}
    builds,comparisons,pending = {},[],[]
    def compare(a,b):
        with contextlib.redirect_stdout(io.StringIO()):
            paired.compare(a.read_bytes(),b.read_bytes(),'Sade',str(a))
        comparisons.append([a.relative_to(tmp).as_posix(),b.relative_to(tmp).as_posix()])
    for tag in REVS:
        folder = tmp/tag
        spvs = {file.name:digest(file) for file in (folder/'spv').glob('*.spv')}
        require(spvs==expected and len(spvs)==42,'source SPIR-V mismatch '+tag)
        ran = read_json(folder/'initial.json')
        observed = read_json(folder/'trace.json')
        require(all(digest(folder/name)==h for info in (ran['build'],observed) for name,h in info.items()),
                'build or trace changed '+tag)
        pre = read_json(tmp/('preflight'+tag+'.json'))
        require(set(pre)=={'modes',*FULL},'preflight absent '+tag)
        streams = {'source':ran['trace']}
        for origin in (FULL if tag in ('220','222','K2') else ()):
            label = 'package'+origin
            if not (folder/(label+'.json')).is_file():
                pending.append([tag,label])
                continue
            streams[label] = read_json(folder/(label+'.json'))
            compare(folder/'source.bin',folder/(label+'.bin'))
        for variant,rec in streams.items():
            output = folder/(variant+'.bin')
            require(rec['runs']==[digest(output)]*2 and rec['size']==output.stat().st_size,
                    'missing or non-deterministic '+tag+' '+variant)
            lines = rec.pop('log')
            require(lines.count('[nr] RenoDX stage: Fast 2 display rule: Sade')==15,'Sade not active')
            rec['driver'] = next(line for line in lines if line.startswith('Vulkan '))
            rec['capture'] = next(line for line in lines if line.startswith('Sade: 720 frames'))
        compare(folder/'source.bin',folder/'observed.bin')
        builds[tag] = dict(build=ran['build'],spv_match=len(spvs),streams=streams,trace=observed,
                           preflight=pre,device=read_json(folder/'gate.json'),powers=read_json(folder/'powers.json'))
    for left,right in combinations(REVS,2):
        compare(tmp/left/'source.bin',tmp/right/'source.bin')
        require((tmp/left/'state.bin').read_bytes()==(tmp/right/'state.bin').read_bytes(),
                'history/slots changed '+left+' '+right)
    positive = inspect_streams(tmp/'220',out)
    write_json(out/'summary.json',dict(**pins,packages=packages,builds=builds,
                                      paired_exact=comparisons,pending_package_pairs=pending,
                                      active_frames_changed_across_strengths=positive,
                                      rejected_controls=negative_controls(tmp/'220'),
                                      surrogate_network=True,silver_optimized_inference_verified=False))
    require(not pending,'incomplete package matrix '+str(pending))
    print('Sade 1/2/3 RGBA, history and both increment slots exact. Silver Optimized weights and control path only.')


def main():
    if len(sys.argv)!=4 or not __debug__:
        raise SystemExit('python3 -B tests/lab222/uc_sade223.py 220.zip 222.zip OUTPUT')
    clear_environment()
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d).resolve()
        for tag in REVS:
            tree(tmp,tag)
        for tag,archive in zip(FULL,sys.argv[1:3],strict=True):
            pack = prepare_zip(Path(archive).resolve(),tmp,tag,tmp/'220/tools/rdna4_219.tsv')
            write_json(tmp/('pack'+tag+'.json'),pack)
        for tag in REVS:
            folder = tmp/tag
            write_json(folder/'gate.json',device_check(folder,tmp/'pack220'))
            write_json(folder/'powers.json',power_switches(folder))
            result = {'modes':switches(folder)}
            for origin in FULL:
                result[origin] = preflight(folder,tmp/('pack'+origin))
            write_json(tmp/('preflight'+tag+'.json'),result)
            info = compile_stage(folder)
            source = record(folder,folder/'spv','source')
            write_json(folder/'initial.json',dict(build=info,trace=source))
            write_json(folder/'trace.json',trace(folder))
            for origin in (FULL if tag in ('220','222','K2') else ()):
                label = 'package'+origin
                rec = record(folder,tmp/('pack'+origin)/SPV,label)
                write_json(folder/(label+'.json'),rec)
        summary(tmp,Path(sys.argv[3]).resolve())


if __name__=='__main__':
    main()
