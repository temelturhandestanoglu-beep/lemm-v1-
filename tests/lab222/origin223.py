"""Offline probe. Only the deterministic network stand-in introduces the four test strips.

Capture the network I/O, Sade display answer and actual look dispatch in the existing
sade217 fixture. The two extra readbacks in the engine exist only in a temporary
test copy. Check their transparency against a build of the unchanged engine.
"""
from pathlib import Path
import csv
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from halo223 import BASE, REF, WEIGHTS, program
from edge_vk223 import run, sha

T = BASE / 'tests'
UP = BASE / 'third_party/mochizuki'
CORE = UP / 'windows/src/core'
BACK = BASE / 'OptiScaler/dlssnr/backend'
W, H, LENGTH = 128, 72, 4
# y=[0,18),[18,36),[36,54),[54,72). At least 5 px clear of other strips in each ROI.
BANDS = [('dark+1', 63), ('bright+1', 64), ('dark+4', 63), ('bright-1', 64)]
NET = """
    // A small chromatic edit is present in both controls.
    vec3 rgb = x.rgb + vec3(.015625,.01171875,.0078125);
#ifdef INJECT
    int band = p.y / 18;
    if (band == 0 && p.x == 63 || band == 1 && p.x == 64 ||
        band == 2 && p.x >= 60 && p.x <= 63) rgb += .25;
    if (band == 3 && p.x == 64) rgb -= .125;
#endif
    imageStore(dst,p,vec4(clamp(rgb,0.,1.),x.a));
}
"""
SETUP = """
        { MochizukiNrControls c {};
        c.struct_size = sizeof c;
        c.apply_model = c.renodx = c.reno_nr_enabled = 1;
        require(DlssNr::Profile221::Apply(c, opts) == opts.LemmyDualHalo.v, "profile handoff");
        if (c.reno_look_mode) {
            // LOOK_FIELDS
        }
        } stage.set(s);
        for (unsigned y=0; y<H; ++y)
            for (unsigned x=0; x<W; ++x) {
                auto p = colour.mapped + y*colour.pitch + x*4;
                p[0] = p[1] = p[2] = x < 64 ? 40 : 150;
                p[3] = 255;
                std::memset(motion.mapped + y*motion.pitch + x*4, 0, 4);
            }
"""
PRE = """
#include "OptiScaler/dlssnr/backend/Profile221.h"
template <typename T> struct Option { T v; T value_or_default() const { return v; } };
struct {
    Option<unsigned> LemmyLookProfile;
    Option<float> LemmyLookStrength {1.f};
    Option<bool> LemmyDualHalo, LemmySkinGuard;
} opts {};
"""
TAPS = """
Stage* shared223;
Tap* stages;
bool shaped;
void capture223(VkImage composed, VkImage look, bool dispatch) {
    stages->take(0, composed);
    stages->take(1, look);
    shaped = dispatch;
}
std::ofstream data223;
"""
RECORD = """
        auto put = [&](const void* a, size_t n) { data223.write(static_cast<const char*>(a), n); };
        require(stage.sade_active()==3 && calls==(i ? 1u : 2u), "Sade fallback or wrong network calls");
        for (unsigned k=0; k<calls; ++k) {
            require(out.restarts.back()[k] == (i==0), "reset mismatch");
            data223.put(char(slots[k]));
            put(tap.mapped[k], Tap::bytes);
#ifdef CAPTURE
            put(answer.mapped[k], Tap::bytes);
#endif
        }
#ifdef CAPTURE
        require(shaped == (opts.LemmyLookProfile.v != 0 || opts.LemmyDualHalo.v), "look dispatch");
        for (unsigned k=0; k<2; ++k) put(look.mapped[k], Tap::bytes);
#endif
        for (auto& image : {&out.shown.back(), &out.rgb.back()}) put(image->data(), image->size());
"""
MAIN = """
#ifdef CAPTURE
    // Warm variant resets the stage at frame 0 of each case. The control builds
    // a fresh Stage every time. Verify slot inputs and final RGB bit for bit.
    StageConfig cfg {};
    cfg.shaders = argv[2];
    cfg.width = cfg.nr_width = W;
    cfg.height = cfg.nr_height = H;
    cfg.frame_format = VK_FORMAT_R8G8B8A8_UNORM;
    Stage shared(gpu,cfg);
    shared223 = &shared;
#endif
    data223.open(argv[3], std::ios::binary);
    data223.exceptions(std::ios::failbit | std::ios::badbit);
    for (unsigned profile : {0u,1u,2u})
        for (bool dual : {false,true})
            for (float strength : {2.f,3.f}) {
                opts.LemmyLookProfile.v = profile;
                opts.LemmyDualHalo.v = dual;
                play(gpu, net, tap, argv[2], std::vector<Choice>(4, {V3,strength}), 0, 4, {"probe"});
            }
    data223.close();
"""


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError(a)
    return s.replace(a, b)


def fixture(tmp):
    fast = (T/'fast217.cpp').read_text()
    (tmp/'fast217_fixture.inc').write_text(once(fast, 'int main(', 'int fast217Main('))
    (tmp/'probe.comp').write_text((T/'fast217.comp').read_text().split('    vec3 base =')[0] + NET)
    controls = (BACK/'mochizuki_runtime/MochizukiRenoOptions.inc').read_text()
    fields = re.findall(r'RDX_\w\((reno_look_\w+), (look_\w+),', controls)
    if len(fields) != 21:
        raise ValueError('look field count')
    setup = SETUP.replace('// LOOK_FIELDS', '\n'.join(f's.{b}=c.{a};' for a,b in fields))
    f = (T/'sade217.cpp').read_text().split('\nint main(')[0]
    f = once(f, '        stage.set(s);\n        draw(colour, motion, depth, i, scene);', setup)
    f = once(f, '    Stage stage(gpu, cfg);', """
#ifdef CAPTURE
    Stage& stage = *shared223;
#else
    Stage stage(gpu, cfg);
#endif""")
    f = once(f, '    Played out;', '    Played out; unsigned slots[2] {}; Tap answer(gpu), look(gpu); stages=&look;')
    f = once(f, 'tap.take(calls++, p.image);', 'slots[calls]=pass; tap.take(calls++, p.image);')
    f = once(f, 'net.record(p, n);', 'net.record(p, n);\n#ifdef CAPTURE\nanswer.take(calls-1,n.image);\n#endif')
    f = once(f, 'vkCmdCopyImageToBuffer(gpu.cmd, image, VK_IMAGE_LAYOUT_GENERAL, buffer[call], 1, &c);',
             '''vkCmdCopyImageToBuffer(gpu.cmd, image, VK_IMAGE_LAYOUT_GENERAL, buffer[call], 1, &c);
        b.srcAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
        b.dstAccessMask = rw;
        vkCmdPipelineBarrier(gpu.cmd, transfer, all, 0, 1, &b, 0, nullptr, 0, nullptr);''')
    f = once(f, '        out.inputs.emplace_back();', RECORD + '        out.inputs.emplace_back();')
    f = once(f, '// Frames [first, last)', '}\n' + TAPS + '\nnamespace {\n// Frames [first, last)')
    (tmp/'stage218.inc').write_text(PRE + f)
    main = (T/'compare218.inc').read_text()
    (tmp/'check.cpp').write_text(main.split('    std::ofstream stream(')[0] + MAIN + '    return 0;\n}\ncatch ' +
                                main.split('\ncatch ')[1])
    # Instrument only a scratch copy of the host. Neither shader code nor state is replaced.
    source = (CORE/'nr_renodx.cpp').read_text()
    source = once(source, '#include <algorithm>', '#include <algorithm>\nvoid capture223(VkImage,VkImage,bool);')
    dispatch = '                m.dispatch(cmd, program, set_of(program, v), &ip, sizeof ip,'
    source = once(source, dispatch, '                if (ip.strength_delta != s.fast_strength - 2.f) throw std::runtime_error("strength mismatch");\n' + dispatch)
    anchor = '        const bool decode_up = up_fused && route.transport;'
    source = once(source, anchor, '''        if (route.transport || route.fused_decode) throw std::runtime_error("unexpected route");
        capture223(m.neural.handle, route.shaped ? m.look_out.handle : m.neural.handle, route.shaped);
''' + anchor)
    (tmp/'probe.cpp').write_text(source)


def compile_probe(tmp):
    fixture(tmp)
    for label, args in [('plain', [CORE/'nr_renodx.cpp']), ('tap', ['-DCAPTURE', 'probe.cpp'])]:
        subprocess.run([os.getenv('CXX', 'g++'), '-std=c++20', '-pthread', '-O2',
                        '-I', os.getenv('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
                        '-I', CORE, '-I', BASE, '-I', T, 'check.cpp', *args, '-l:libvulkan.so.1', '-o', label],
                       cwd=tmp, check=True)
    for mode,args in [('clean', []), ('strips', ['-DINJECT'])]:
        subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3',*args,'probe.comp','-o',mode+'.spv'],
                       cwd=tmp, check=True)


def read(blob):
    stream = io.BytesIO(blob)
    control = io.BytesIO()

    def image(network):
        if network:
            a = np.frombuffer(stream.read(W*H*8), '<f2').reshape(H,W,4)
        else:
            a = np.frombuffer(stream.read(W*H*3), 'u1').reshape(H,W,3)
        if not np.isfinite(a).all():
            raise ValueError('non-finite readback')
        return a

    result = {}
    for profile in range(3):
        for dual in (0,1):
            for strength in (2,3):
                for i in range(LENGTH):
                    row = {}
                    for slot in ([0,1] if i==0 else [i % 2]):
                        actual = stream.read(1)
                        if actual != bytes([slot]):
                            raise ValueError('slot mismatch')
                        control.write(actual)
                        row['P'+str(slot)] = p = image(True)
                        control.write(p.tobytes())
                        row['A'+str(slot)] = image(True)
                    row['Sade'],row['look'] = image(True),image(True)
                    row['F'],row['U'] = image(False),image(False)
                    control.write(row['F'].tobytes())
                    control.write(row['U'].tobytes())
                    if not (np.all(row['F'][:,:64]==40) and np.all(row['F'][:,64:]==150)):
                        raise ValueError('input mismatch')
                    key = (profile,dual,strength,i)
                    result[key] = row
                    # All experiments start fresh. A look control or display strength must
                    # not alter the slot inputs. A look control must not alter composition.
                    for name, a in row.items():
                        if name not in ('look','U'):
                            ref = result[0,0,strength if name=='Sade' else 2,i][name]
                            if a.tobytes() != ref.tobytes():
                                raise ValueError(f'cross-setting change in {name} in {key}')
    if stream.read():
        raise ValueError('unexpected trailing data')
    return result, control.getvalue()


def compile_renodx(tmp):
    spec = importlib.util.spec_from_file_location('engine', BASE/'tools/build-mochizuki-renodx.py')
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    build.slangc = lambda _: Path(shutil.which('slangc'))
    build.main(UP, tmp/'spv', tmp/'scratch', shutil.which('glslangValidator'))


def execute(tmp, mode, meta):
    raw = {}
    for label in ['plain','tap','tap']:
        path = tmp / 'readback'
        p = subprocess.run([tmp/label, tmp/(mode+'.spv'), tmp/'spv', path, label], cwd=tmp, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode or re.search(r'Validation Error|VUID-|SYNC-HAZARD', p.stdout):
            raise RuntimeError(p.stdout[:4000])
        meta['device'] = [line for line in p.stdout.splitlines() if line.startswith('Vulkan ')]
        data = path.read_bytes()
        if label in raw and raw[label] != data:
            raise ValueError('non-identical repeat')
        raw[label] = data
    frames, control = read(raw['tap'])
    if raw['plain'] != control:
        raise ValueError('instrumentation changed P, F or U')
    meta[mode] = {key: sha(blob) for key,blob in raw.items()}
    return frames


def post(clean, strips, meta):
    # Bright-only diagnostic. Never stack the filters. The real bridge is not
    # running in this Linux fixture. U is the decoded result before Surface.
    series = [row for dataset in [clean,strips] for key,row in dataset.items() if not key[1]]
    def rgba(k):
        return np.stack([np.dstack((a[k].astype('f')/255, np.ones((H,W),'f'))) for a in series])
    f, u = rgba('F'),rgba('U')
    meta['surface'] = {}
    for label, shader in [('DXBC','dxbc'),('B',program('B')),('C',program('C'))]:
        stats = {}
        result = run(f,u,shader=shader,metadata=stats)
        if not np.array_equal(result[...,3],u[...,3]) or result.tobytes()!=run(f,u,shader=shader).tobytes():
            raise ValueError('alpha or repeat')
        meta['surface'][label] = stats
        for row,x in zip(series,result):
            row[label] = x[...,:3]


def rows(clean, strips):
    for (profile,dual,strength,i), row in strips.items():
        target = clean[profile,dual,strength,i]
        for band,(name,x) in enumerate(BANDS):
            y = 18*band + 9
            line = dict(profile=profile,dual=dual,strength=strength,frame=i,band=name,x=x,y=y)
            # Network and look samples are proxy values. Remaining stages are SDR codes.
            for k in ['P0','A0','P1','A1','Sade','look','F','U','DXBC','B','C']:
                for prefix,data in [('clean',target),('inj',row)]:
                    value = None
                    if k in data:
                        scale = 255 if k in ['DXBC','B','C'] else 1
                        value = round(float(data[k][y,x,:3] @ WEIGHTS)*scale,6)
                    line[prefix+k] = value
            # Cover the entire width and all rows, including strip endpoints.
            # There is only one global clean target, the same decoded clean U.
            roi = np.s_[18*band:18*(band+1),:]
            ref = target['U'][roi].astype('f')/255
            for k in ['U','DXBC','B','C']:
                metrics = {a: None for a in ['H','D','E','peak','cleanChanges']}
                if k in row:
                    pred = row[k][roi] if k!='U' else row[k][roi].astype('f')/255
                    orig = target[k][roi] if k!='U' else ref
                    delta = (pred.astype('d')-ref) @ WEIGHTS
                    pos = np.maximum(delta,0)
                    metrics.update(H=pos.sum(),D=np.maximum(-delta,0).sum(),E=abs(delta).sum(),peak=pos.max(),
                                   cleanChanges=np.any(orig!=ref,axis=-1).sum())
                line.update({k+'_'+name: value for name,value in metrics.items()})
            yield line


def probe(folder, tmp):
    paths = [UP, BACK/'Profile221.h', BACK/'mochizuki_runtime/MochizukiRenoOptions.inc',
             BACK/'mochizuki_runtime/MochizukiNrControls.h', BASE/'tools/build-mochizuki-renodx.py',
             *[T/name for name in ['fast217.comp','sade217.cpp','fast217.cpp','compare218.inc','reno_gpu216_vk.cpp']]]
    subprocess.run(['git','diff','--exit-code',REF,'--',*paths],cwd=BASE,check=True)
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK'] = '1'
    compile_probe(tmp)
    compile_renodx(tmp)
    meta = dict(source=REF,tool=sha(Path(__file__).read_bytes()),repeats=2,
                comparison='fresh unmodified host vs reset capture. Exact slot IDs, network inputs, source and decoded RGB',
                binary={p.name: sha(p.read_bytes()) for p in
                        [tmp/'plain',tmp/'tap',tmp/'probe.cpp',tmp/'clean.spv',tmp/'strips.spv',
                         *sorted((tmp/'spv').glob('*.spv'))]})
    clean = execute(tmp,'clean',meta)
    strips = execute(tmp,'strips',meta)
    post(clean,strips,meta)
    folder.mkdir(parents=True,exist_ok=True)
    data = list(rows(clean,strips))
    with (folder/'origin.csv').open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    meta['csv'] = sha((folder/'origin.csv').read_bytes())
    (folder/'origin.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as scratch:
        probe(Path(sys.argv[1]),Path(scratch))
