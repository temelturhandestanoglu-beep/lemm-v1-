"""Offline only. Recover a one-sided edited reference after Sade, inside look_compose.

Use the origin223 host and deterministic substitute. No weights, history changes
or game. Inputs to the correction are ordinary look textures and constants.
"""
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

import hold_look223 as hold
from origin223 import BASE, CORE, T, UP, W, H, REF, compile_renodx, fixture, once, sha
from look_cap223 import measure, compile_test

HERE = Path(__file__).resolve().parent
EVIDENCE = BASE/'evidence/2.1.23/origin'
PLAN = 'e2daf3f0dc82a15c640bdfcf435a23626de089c96c3366077625ffec10bd1c2d'
SEED = 410927


def host(tmp):
    fixture(tmp)
    # Lab-only positive handoff, not inferred from the two gain values.
    path = tmp/'probe.cpp'
    code = once(path.read_text(), 'void capture223(VkImage,VkImage,bool);',
                'void capture223(VkImage,VkImage,bool);\nbool dualSelected223();')
    line = 'look::Constants lc = look::make_constants(shaping, lf);'
    path.write_text(once(code, line, line+'\n        if (dualSelected223()) lc.flags |= 256u;'))
    path = tmp/'stage218.inc'
    code = once(path.read_text(), 'Tap* stages;', '''
bool dualSelected223() { return opts.LemmyDualHalo.v; }
uint8_t game223[W*H*3];
Tap* stages;''')
    path.write_text(once(code,'p[0] = p[1] = p[2] = x < 64 ? 40 : 150;',
                         'std::memcpy(p,game223+3*(y*W+x),3);'))
    # Reset at the start of every independent four-frame clip. Share only the warmed pipelines.
    path = tmp/'check.cpp'
    code = once(path.read_text(),'    Surrogate net(gpu, argv[1]);','')
    code = once(code,'    data223.open(argv[3], std::ios::binary);','''
    std::ifstream jobs(argv[1]);
    for (std::string name; jobs >> name;) {
        std::ifstream source(name+".rgb",std::ios::binary);
        source.read(reinterpret_cast<char*>(game223),sizeof game223);
        require(source.good(),"invalid source");
        Surrogate net(gpu,(name+".spv").c_str());
        data223.open(std::string(argv[3])+"/"+name,std::ios::binary);''')
    path.write_text(once(code,'    data223.close();','    data223.close();\n    }'))
    subprocess.run([os.getenv('CXX','g++'),'-std=c++20','-O1','-pthread','-DCAPTURE',
                    '-I',os.getenv('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
                    '-I',CORE,'-I',BASE,'-I',T,'check.cpp','probe.cpp','-l:libvulkan.so.1','-o','host'],
                   check=True,cwd=tmp)


def compile_look(tmp, repair=False):
    root = UP/'windows/shaders/renodx'
    out = tmp/'candidate'
    shutil.copytree(tmp/'spv',out,dirs_exist_ok=True)
    wrapper = tmp/'vk_look_compose.comp.slang'
    wrapper.write_text('#define RENODX_VULKAN 1\n#include "look_compose.cs_5_1.hlsl"\n')
    hlsl = tmp/'look_compose.cs_5_1.hlsl'
    baseline = (root/hlsl.name).read_text()
    spirv = out/'renodx_look_compose.spv'

    def compile_one(source):
        hlsl.write_text(source)
        subprocess.run(['slangc',wrapper,'-I',root,'-target','spirv','-profile','glsl_460',
                        '-entry','main','-stage','compute','-O2','-o',spirv],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',spirv],check=True)
        return sha(spirv.read_bytes())

    original = compile_one(baseline)
    if original != sha((tmp/'spv'/spirv.name).read_bytes()):
        raise ValueError('look build mismatch')
    marker = '[numthreads(16, 16, 1)]'
    algorithm = (HERE/'model_side223.hlsli').read_text()
    if repair:
        # Refine the same estimator. The initial version could not remove
        # a positive bias in the broad component when Detail exceeds Tone.
        # Keep its exact source and readbacks available as an independent build.
        algorithm = once(algorithm, 'float3 shown, float peak, float trough)',
                         'float3 shown, float peak, float trough, float measuredBroad)')
        needle = '    if (all(shown>=target'
        algorithm = once(algorithm, needle, '''    // A positive broad-band bias subtracts light when Detail > Tone.
    // Remove only that contamination when the centre and reference
    // have exactly the same proxy AND the same network answer.
    if (Detail>Tone && measuredBroad>bands.x && all(surface==Proxy223(a))
        && all(Answer223(p)==Answer223(a)) && all(shown<=target)) return target;
''' + needle)
    trial = once(baseline,marker,algorithm+'\n'+marker)
    anchor = 'LookOutput[pixel] = float4(SrgbEncode(x.n * exp2(x.t * (shaped - x.e))), guide);'
    trial = once(trial,anchor,'''float3 display = SrgbEncode(x.n * exp2(x.t * (shaped - x.e)));
  if ((Flags & 256u) != 0u && Halo > 0.0 && HaloBright > 0.0)
    display = SurfaceEdit223(pixel, display, peak, trough);
  LookOutput[pixel] = float4(display, guide);''')
    if repair:
        trial = once(trial,'SurfaceEdit223(pixel, display, peak, trough)',
                     'SurfaceEdit223(pixel, display, peak, trough, current.x)')
    candidate = compile_one(trial)
    if original == candidate:
        raise ValueError('identical shader')
    return dict(original=original, candidate=candidate, algorithm=sha(algorithm.encode()))


def stimulus(tmp, name, frame, code, defines=()):
    (tmp/(name+'.rgb')).write_bytes(frame.tobytes())
    (tmp/'network.comp').write_text(code)
    subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3',*defines,'network.comp','-o',name+'.spv'],
                   cwd=tmp,check=True)


def development(tmp):
    frame = np.full((H,W,3),40,'u1')
    frame[:,64:] = 150
    kernel = (tmp/'probe.comp').read_text()
    names = {}
    for name in ['clean','strips','moderate']:
        code = once(kernel,'rgb += .25;','rgb += .0625;') if name=='moderate' else kernel
        stimulus(tmp,name,frame,code,[] if name=='clean' else ['-DINJECT'])
        names[name] = frame
    y,x = np.indices((H,W))
    plans = [('clean','clean','clean','clean',np.ones((H,W),bool),np.zeros((H,W),bool))]
    for name in ['strips','moderate']:
        for j,(key,lit) in enumerate([('dark1',x==63),('bright1',x==64),('dark4',(x>=60)&(x<64)),('dim',x==64)]):
            polarity = 'negative' if j==3 else 'positive'
            plans.append((key,polarity,name,'clean',y//18==j,lit&(y//18==j)))
    return names,plans


def render(tmp, label, names, trace):
    path = tmp/label
    path.mkdir(exist_ok=True)
    (tmp/'jobs').write_text('\n'.join(names)+'\n')
    shaders = dict(released='spv',trial='candidate',signed='prior/capped')[label]
    trace[label] = {}
    for run in range(2):
        p = subprocess.run([tmp/'host','jobs',shaders,label,'V3'],
                           text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,cwd=tmp)
        if p.returncode or re.search('Validation Error|VUID-|SYNC-HAZARD',p.stdout):
            raise RuntimeError(p.stdout[:4000])
        trace['device'] = [l for l in p.stdout.splitlines() if l.startswith('Vulkan ')]
        fields = {name:sha((path/name).read_bytes()) for name in names}
        if run and fields!=trace[label]:
            raise ValueError('unstable readback')
        trace[label] = fields
        print(label,run+1,fields,flush=True)


def inspect_pair(b, k, c, roi, injected, positive):
    region = np.where(roi)[0]
    sl = np.s_[region.min():region.max()+1,:]
    if not roi[sl].all():
        raise ValueError('expected complete rows')
    mb, db = measure(b[sl], c[sl])
    mk, dk = measure(k[sl], c[sl])
    for metrics,delta in [(mb,db),(mk,dk)]:
        outside = delta[~injected[sl]]
        metrics.update(columnSpan=(delta>=1/255).sum(axis=0).max(),
                       outsideH=np.maximum(outside,0).sum(),outsideD=np.maximum(-outside,0).sum(),
                       outsideE=abs(outside).sum())
    different = np.any(b!=k,axis=-1)
    was = np.any(b!=c,axis=-1)
    remains = np.any(k!=c,axis=-1)
    spill = int((roi&~was&remains).sum())
    new_dark = int((dk<np.minimum(db,0)).sum())
    new_white = int((dk>np.maximum(db,0)).sum())
    count = int((roi&different).sum())
    gain = 100*(1-mk['H']/mb['H']) if positive and mb['H'] else None
    ratio = mk['E']/mb['E'] if positive and mb['E'] else None
    ok = (not (spill or new_dark or new_white) and gain is not None and
          mk['H']<=.1*mb['H'] and mk['E']<=.1*mb['E'] and
          all(mk[t]<=mb[t] for t in ['D','rgb','peak','p95','p99','area','span','columnSpan','outsideH','outsideD','outsideE'])) if positive else count==0
    result = dict(changed=count, spill=spill, newDark=new_dark, newWhite=new_white,
                  outsideChanges=int((roi&~injected&different).sum()),
                  outsideErrors=int((roi&~injected&remains).sum()), G_B=gain, E_ratio=ratio,
                  passed=int(ok))
    result.update({'B_'+name:v for name,v in mb.items()})
    result.update({'K_'+name:v for name,v in mk.items()})
    return result


def compare(tmp, names, plans, trace, channel):
    old,new = [{n:hold.read(tmp/path/n,frame) for n,frame in names.items()}
               for path in ['released',channel]]
    trace['preLookPairs'] = trace['dualOffPairs'] = 0
    for name in names:
        for key,a in old[name].items():
            b = new[name][key]
            if a[:2]!=b[:2]:
                raise ValueError('slot or Sade drift')
            trace['preLookPairs'] += 1
            if not key[1]:
                if a[2]!=b[2] or not np.array_equal(a[3],b[3]):
                    raise ValueError('off drift')
                trace['dualOffPairs'] += 1
    rows = []
    for case,kind,name,clean,roi,band in plans:
        for key, base in old[name].items():
            p,dual,s,i = key
            if not dual:
                continue
            b = base[3]
            k = new[name][key][3]
            c = old[clean][key][3]
            result = inspect_pair(b,k,c,roi,band,kind=='positive')
            rows.append(dict(clip=name,case=case,kind=kind,profile=p,strength=s,frame=i,**result))
    return rows


def write_table(out,label,rows,trace):
    path = out/(label+'.csv')
    with path.open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    trace['csv'] = sha(path.read_bytes())
    (out/(label+'.json')).write_text(json.dumps(trace,indent=2)+'\n')


def independent(tmp, trace):
    rng = np.random.default_rng(SEED)
    y,x = np.indices((H,W))
    step = np.floor(rng.integers(32,41)+rng.uniform(.105,.175)*(x[0]-64)).astype(int)
    wave = np.floor(rng.integers(46,63)+rng.uniform(5.,9.)*np.sin(y[:,0]/rng.uniform(6.,9.)+rng.uniform(.2,2.8))).astype(int)
    bend = np.floor(rng.integers(55,72)+rng.uniform(.011,.020)*(y[:,0]-rng.integers(28,44))**2).astype(int)
    kernel = (tmp/'probe.comp').read_text().split('    // A small chromatic')[0]
    names, plans = {}, []
    trace['seed'] = SEED
    trace['scenes'] = {}
    all_roi = np.ones((H,W),bool)
    for key, edge, dist, sign, lo, hi, injection in [
        ('slope',step,y-step[None,:],'p.y-edge[p.x]',-2,0,'.075'),
        ('reverse',wave,wave[:,None]-x,'edge[p.y]-p.x',0,5,'.11'),
        ('concave',bend,x-bend[:,None],'p.x-edge[p.y]',-9,0,'.16*float(d+10)/9.')]:
        colors = rng.integers(25,76,3),rng.integers(155,181,3)
        edits = rng.integers(4,14,(2,3))
        rim = rng.integers([229,201,116],[255,229,172],3)
        frame = np.where(dist[...,None]<0,*colors).astype('u1')
        lit_frame = frame.copy()
        lit_frame[dist==-1] = rim
        as_list = lambda a: ','.join(map(str,a))
        common = kernel+f'''
    const int edge[{len(edge)}] = int[{len(edge)}]({as_list(edge)});
    int d = {sign};
    vec3 edit = (x.g<.49 ? vec3({as_list(edits[0])}) : vec3({as_list(edits[1])}))/512.;
    float light = 0.;
'''
        clean = key+'_clean'
        trace['scenes'][key] = dict(colors=[a.tolist() for a in colors],editsOver512=edits.tolist(),
                                    rim=rim.tolist(),edge=edge.tolist(),normal=sign,rangeExcl=[lo,hi],
                                    dose=injection)
        for kind, pic, delta, band in [
            ('clean',frame,'',~all_roi),
            ('positive',frame,f'if (d>={lo} && d<{hi}) light={injection};',(dist>=lo)&(dist<hi)),
            ('negative',frame,'if (d==0) light=-.08;',dist==0),
            ('rim',lit_frame,'',dist==-1)]:
            name = key+'_'+kind
            code = common+'    '+delta+'''
    imageStore(dst,p,vec4(clamp(x.rgb+edit+light,0.,1.),x.a));
}
'''
            stimulus(tmp,name,pic,code)
            names[name] = pic
            plans.append((key,kind,name,name if kind=='rim' else clean,all_roi,band))
            # Same bytes reinterpreted as a wanted edit. These are NOT more observations.
            if kind=='positive':
                plans.append((key,'wanted',name,name,all_roi,band))
    return names,plans


def guide_hash(path):
    data = path.read_bytes()
    offset = 0
    n = H*W
    guides = []
    for i in range(48):
        offset += (1+(i%4==0))*(1+16*n)+8*n
        look = np.frombuffer(data,'<u2',4*n,offset)
        guides.append(look[3::4].tobytes())
        offset += 8*n+6*n
    if offset!=len(data):
        raise ValueError('guide readback length')
    return sha(b''.join(guides))


def guard(plan):
    signatures = {
        plan: PLAN,
        CORE/'nr_renodx.cpp': '76901f318587b1c09249b25760cd054b3e9e83134543ac9a65974a5f477e8594',
        UP/'windows/shaders/renodx/look_compose.cs_5_1.hlsl':
            '42b1ae38283c47221037be0a299be24e299f17f10e22e70dfd098314886e9bbb',
        BASE/'OptiScaler/dlssnr/backend/Profile221.h':
            '28cfe573fa87a951cbf98bae847391aa915f8fe05ea48018e4c1379b9d776103'}
    for path,digest in signatures.items():
        if sha(path.read_bytes()) != digest:
            raise ValueError('unexpected reference file '+str(path))


def report(tmp, out, label, names, plans, trace):
    channel = 'signed' if label=='signed' else 'trial'
    for name in names:
        if guide_hash(tmp/'released'/name)!=guide_hash(tmp/channel/name):
            raise ValueError('look guide drift')
    trace.update(plan=PLAN, source=REF, tool=sha(Path(__file__).read_bytes()), repeats=2,
                 header=sha((HERE/'model_side223.hlsli').read_bytes()),
                 guidePairs=48*len(names),
                 inputs={n:sha(f.tobytes()) for n,f in names.items()},
                 networks={n:sha((tmp/(n+'.spv')).read_bytes()) for n in names})
    rows = compare(tmp,names,plans,trace,channel)
    if label.startswith('dev'):
        legacy = json.loads((EVIDENCE/'cap.json').read_text())
        if legacy['old']!=trace['released'] or legacy['original']!=trace['original']:
            raise ValueError('baseline readbacks differ from signed-only experiment')
        origin = json.loads((EVIDENCE/'origin.json').read_text())
        detail = json.loads((EVIDENCE/'detail.json').read_text())
        if any(origin[k]['tap']!=trace['released'][k] for k in ['clean','strips']):
            raise ValueError('different primary development capture')
        if any(detail[k]!=trace['released'][k] for k in ['clean','moderate']):
            raise ValueError('different secondary development capture')
        # The clean row there compares to Dual off. Only compare signed doses.
        cases = dict(zip(('dark1','bright1','dark4','dim'),('dark+1','bright+1','dark+4','bright-1')))
        with (EVIDENCE/'cap.csv').open(newline='') as stream:
            prev = {(r['mode'],r['band'],int(r['profile']),int(r['strength']),int(r['frame'])):r
                    for r in csv.DictReader(stream)}
        for r in rows:
            if r['kind']=='clean':
                continue
            a = prev[r['clip'],cases[r['case']],r['profile'],r['strength'],r['frame']]
            if any(float(a['old_'+m])!=r['B_'+m] for m in 'HDE'):
                raise ValueError('different target for comparison')
    trace['groups'] = {}
    for kind in sorted({r['kind'] for r in rows}):
        selected = [r for r in rows if r['kind']==kind]
        trace['groups'][kind] = dict(passed=sum(r['passed'] for r in selected),total=len(selected))
    trace['diagnostic'] = 'rejected' if not all(r['passed'] for r in rows) else 'local thresholds only'
    write_table(out,label,rows,trace)
    print(label,trace['diagnostic'],trace['groups'],flush=True)


def signed_reference(tmp, out, names, plans, locked):
    # Separate previous arm after freezing/reporting. Never stack both.
    prior = tmp/'prior'
    shutil.copytree(tmp/'spv',prior/'spv')
    shader = compile_test(prior)
    legacy = json.loads((EVIDENCE/'cap.json').read_text())
    if any(shader[k]!=legacy[k] for k in ['original','trial','header']):
        raise ValueError('different signed-only program')
    trace = {k:locked[k] for k in ['released','seed','scenes']}
    trace['prior'] = shader
    render(tmp,'signed',names,trace)
    report(tmp,out,'signed',names,plans,trace)


def preview(tmp, out, locked):
    """Fixed Full N 3.00 cross sections. The first row covers just the upper ROI."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from halo223 import WEIGHTS

    def image(folder,name):
        game = np.frombuffer((tmp/(name+'.rgb')).read_bytes(),'u1').reshape(H,W,3)
        return hold.read(tmp/folder/name,game)[2,1,3,0][3]

    fig, ax = plt.subplots(3,5,figsize=(14.4,5.9),gridspec_kw={'width_ratios':[1,1,1,1,1.8]})
    fig.subplots_adjust(top=.81,left=.06,bottom=.15,right=.98,wspace=.17,hspace=.28)
    data, ys = [], []
    fig.suptitle('Aynı düzenlemeyi koruma deneyi   ·   Full N   ·   Sade 3,00   ·   ilk kare',fontsize=15,y=.975)
    for n,title in enumerate(['C  ·  hedef','B  ·  2.1.22','K  ·  yerel tahmin','K − C','Yatay luma farkı (SDR kodu)']):
        ax[0,n].set_title(title,fontsize=11,pad=11)
    for i,(key,title) in enumerate([('strips','Düz, 1 px'),('reverse','Ters, 5 px'),('concave','İçbükey, 9 px')]):
        clean = 'clean' if i==0 else key+'_clean'
        name = 'strips' if i==0 else key+'_positive'
        c,b,k = image('released',clean),image('released',name),image('trial',name)
        db = (b.astype('d')-c)@WEIGHTS
        dk = (k.astype('d')-c)@WEIGHTS
        y = 9 if i==0 else int(np.argmax(abs(dk[9:H-8]).sum(axis=1)))+9
        ys.append(str(y))
        centre = 64 if i==0 else locked['scenes'][key]['edge'][y]
        cut = np.s_[y-9:y+9,centre-18:centre+18]
        xx = np.arange(centre-18,centre+18)
        ax[i,0].set_ylabel(title,fontsize=10)
        for j,rgb in enumerate([c,b,k,dk]):
            a = ax[i,j]
            if j==3:
                a.imshow(rgb[cut],cmap='RdBu_r',vmin=-3,vmax=3,interpolation='nearest')
            else:
                a.imshow(rgb[cut],interpolation='nearest')
            a.set(xticks=[],yticks=[])
            for line in a.spines.values():
                line.set_visible(False)
        axis = ax[i,4]
        for d,color,label in [(db,'#ba5235','B − C'),(dk,'#034f7e','K − C')]:
            axis.step(xx,d[y,xx],where='mid',lw=1.8,label=label,color=color)
        axis.set(xlim=(xx.min()-.5,xx.max()+.5),ylim=(-3,65))
        axis.grid(axis='y',alpha=.2)
        axis.tick_params(labelsize=8)
        if i==0:
            axis.legend(loc='upper right',fontsize=8,frameon=False)
        for x in xx:
            row = dict(clip=name,x=x,y=y,B_minus_C=db[y,x],K_minus_C=dk[y,x])
            for prefix,frame in [('C',c),('B',b),('K',k)]:
                row.update({prefix+'_'+ch:v for ch,v in zip('RGB',frame[y,x])})
            data.append(row)
    fig.text(.07,.06,'36 × 18 piksel. K − C haritasında mavi koyu, kırmızı açık sapma. Doyum ±3 kod. Profiller y = '+', '.join(ys)+'.',fontsize=10)
    fig.text(.07,.022,'İlk satırda düz sınırın ortası, kalan iki satırda tam kesit alınabilen en yüksek E değerli satır gösteriliyor.',fontsize=10)
    fig.savefig(out/'profile.png',dpi=144)
    plt.close(fig)
    with (out/'profile.csv').open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(data[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)


def run_all(tmp, out):
    host(tmp)
    compile_renodx(tmp)
    names,plans = development(tmp)
    reference = {}
    render(tmp,'released',names,reference)
    for repair in (False,True):
        trace = {**reference, **compile_look(tmp,repair)}
        render(tmp,'trial',names,trace)
        report(tmp,out,'dev2' if repair else 'dev1',names,plans,trace)
    locked = {k:trace[k] for k in ('original','candidate','algorithm')}
    if locked['candidate']!='f315c580c0157e5e9c4c3cb5f79aabf05f18b25fe913b3cd98e851d011302aa5':
        raise ValueError('different holdout shader')
    names,plans = independent(tmp,locked)
    for label in ('released','trial'):
        render(tmp,label,names,locked)
    report(tmp,out,'hold',names,plans,locked)
    signed_reference(tmp,out,names,plans,locked)
    preview(tmp,out,locked)


if __name__ == '__main__':
    if len(sys.argv)!=3:
        raise SystemExit('model_side223.py OUT_DIR PATH_TO_ONKAYIT.md')
    guard(Path(sys.argv[2]))
    out = Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=True)
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK'] = '1'
    with tempfile.TemporaryDirectory() as scratch:
        run_all(Path(scratch).resolve(),out)
