"""Isolate a signed edit cap in the RenoDX look pass. No changes to product files.

The reference consists of captures from origin223.py and origin_detail223.py.
Only the lab copy of look_compose changes. No sharpening, model or Sade changes.
"""
from pathlib import Path
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

import origin223 as probe
from halo223 import WEIGHTS


def compile_test(tmp):
    source = probe.UP / 'windows/shaders/renodx'
    trial = tmp/'capped'
    shutil.copytree(tmp/'spv', trial)
    shader = trial/'renodx_look_compose.spv'
    wrapper = tmp/'vk_look_compose.comp.slang'
    wrapper.write_text('#define RENODX_VULKAN 1\n#include "look_compose.cs_5_1.hlsl"\n')
    header = tmp/'look_common.hlsli'
    original = (source/header.name).read_text()
    shutil.copyfile(source/'look_compose.cs_5_1.hlsl', tmp/'look_compose.cs_5_1.hlsl')
    header.write_text(original)

    def compile_look():
        subprocess.run(['slangc', wrapper, '-I', source, '-target','spirv','-profile','glsl_460',
                        '-entry','main','-stage','compute','-O2','-o',shader], check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3', shader],check=True)
        return probe.sha(shader.read_bytes())

    before = compile_look()
    if before != probe.sha((tmp/'spv'/shader.name).read_bytes()):
        raise ValueError('different baseline compiler output')
    anchor = '  const float wmax = smoothstep(1.0, 3.0, m - x.I);'
    text = probe.once(original, anchor, '  const float noLift = Tone * aB + Detail * aD;\n'+anchor)
    anchor = '  float a = Tone * aB + Detail * aD + Detail * mid_lift;'
    header.write_text(probe.once(text, anchor, anchor+'''
  // A dark-band correction must never add a net brightening.
  if (Halo > 0.0 || HaloBright > 0.0)
    a = min(a, max(0.0, noLift));'''))
    after = compile_look()
    if after == before:
        raise ValueError('trial not built')
    return dict(original=before, trial=after, header=probe.sha(header.read_bytes()))


def capture(tmp, folder, variant, name):
    mode = 'spv' if variant == 'old' else 'capped'
    dest = folder/(name+'-'+variant)
    p = subprocess.run([tmp/'tap', tmp/(name+'.spv'), tmp/mode, dest, 'tap'], cwd=tmp, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode or re.search(r'Validation Error|VUID-|SYNC-HAZARD', p.stdout):
        raise RuntimeError(p.stdout[:4000])
    return dest.read_bytes()


def measure(a, c):
    d = (a.astype('d') - c)/255
    e = d @ WEIGHTS
    h = np.maximum(e,0)
    return dict(H=h.sum(), D=np.maximum(-e,0).sum(), E=abs(e).sum(), rgb=abs(d).sum(),
                peak=h.max(), p95=np.percentile(h,95), p99=np.percentile(h,99),
                span=(h>=1/255).sum(axis=1).max(), area=(h>=1/255).sum()), e


def assess(old, trial):
    for mode in ['clean', 'strips', 'moderate']:
        for key,b in old[mode].items():
            p,dual,s,i = key
            k = trial[mode][key]
            for name in b:
                if name not in ('look','U') and b[name].tobytes() != k[name].tobytes():
                    raise ValueError(f'pre-look drift in {mode} {key} {name}')
            if not dual:
                for name in ['look','U']:
                    if b[name].tobytes() != k[name].tobytes():
                        raise ValueError(f'off drift in {mode} {key} {name}')
                continue
            # Clean case: isolate the uplift introduced by Dual relative to the
            # same clean frame with Dual off. Injected cases: preserve the same
            # profile and Dual-on clean target, even if that contains the uplift.
            c = old['clean'][p,int(mode!='clean'),s,i]['U']
            areas = [('all',64)] if mode == 'clean' else probe.BANDS
            for j,(band,x) in enumerate(areas):
                region = slice(None) if mode == 'clean' else slice(18*j,18*(j+1))
                mb,db = measure(b['U'][region],c[region])
                mk,dk = measure(k['U'][region],c[region])
                y = j*18+9
                sample = lambda a: round(float(a[y,x] @ WEIGHTS), 6)
                off = old[mode][p,0,s,i]['U'][region]
                old_lift = (b['U'][region].astype('d')-off) @ WEIGHTS
                new_lift = (k['U'][region].astype('d')-off) @ WEIGHTS
                row = dict(mode=mode,profile=p,strength=s,frame=i,band=band,x=x,y=y,
                           target=sample(c),legacy=sample(b['U']),trial=sample(k['U']),
                           dualPeakOld=old_lift.max(),dualPeakCap=new_lift.max(),
                           dualMinOld=old_lift.min(),dualMinCap=new_lift.min(),
                           newDark=(dk<np.minimum(0,db)).sum(),newWhite=(dk>np.maximum(0,db)).sum(),
                           Hratio=mk['H']/mb['H'] if mb['H'] else None,
                           Eratio=mk['E']/mb['E'] if mb['E'] else None)
                row.update({'old_'+k:v for k,v in mb.items()})
                row.update({'cap_'+k:v for k,v in mk.items()})
                yield row


def figure(path, old, trial):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(10,5.4), layout='constrained',
                             gridspec_kw={'height_ratios':[.64,1]})
    fig.suptitle('Bantsız yapay kontrol  ·  Full N, Sade 3,00, kare 0', fontsize=14)
    ref = old['clean'][2,0,3,0]['U']
    for j,group in enumerate([old,trial]):
        rgb = group['clean'][2,1,3,0]['U']
        y = (rgb.astype('d')-ref)@WEIGHTS
        title = ['2.1.22 çift taraflı açık', 'Deneysel sınır, çift taraflı açık'][j]
        axes[0,j].imshow(rgb[:18,49:80], aspect='auto', interpolation='nearest', extent=(48.5,79.5,18,0))
        axes[0,j].set_title(title)
        axes[0,j].set_axis_off()
        axes[1,j].axvline(63.5, color='#989898', lw=1, linestyle=':')
        axes[1,j].step(np.arange(probe.W), y[9], where='mid', color='#174882', lw=2)
        axes[1,j].set(xlim=(48.5,79.5), ylim=(-.5,3.5),xlabel='x (piksel)')
        axes[1,j].grid(axis='y',alpha=.22)
    axes[1,0].set_ylabel('Çift taraflı kapalıya göre\nluma farkı (SDR kodu)')
    fig.savefig(path,dpi=144)
    plt.close(fig)


def report(folder, original, capped, metadata):
    old, trial = ({k:probe.read(data)[0] for k,data in part.items()} for part in [original,capped])
    table = list(assess(old,trial))
    metadata.update(tool=probe.sha(Path(__file__).read_bytes()), repeats=2,
                    old={k:probe.sha(v) for k,v in original.items()},
                    capped={k:probe.sha(v) for k,v in capped.items()})
    figure(folder/'cap.png', old, trial)
    with (folder/'cap.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    for name in ['cap.png','cap.csv']:
        metadata[name] = probe.sha((folder/name).read_bytes())
    (folder/'cap.json').write_text(json.dumps(metadata, indent=2)+'\n')


def crosscheck(folder):
    reference = json.loads((folder/'origin.json').read_text())
    detail = json.loads((folder/'detail.json').read_text())
    cap = json.loads((folder/'cap.json').read_text())
    expected = dict(clean=reference['clean']['tap'],strips=reference['strips']['tap'],moderate=detail['moderate'])
    if expected != cap['old'] or reference['binary']['renodx_look_compose.spv']!=cap['original']:
        raise ValueError('reference mismatch')


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK'] = '1'
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        probe.compile_probe(tmp)
        probe.compile_renodx(tmp)
        text = probe.once((tmp/'probe.comp').read_text(), 'rgb += .25;', 'rgb += .0625;')
        (tmp/'moderate.comp').write_text(text)
        subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.3', '-DINJECT',
                        'moderate.comp', '-o', 'moderate.spv'], cwd=tmp,check=True)
        meta = compile_test(tmp)
        old, trials = {}, {}
        for name in ['clean','strips','moderate']:
            # The two independent reference captures are verified by their hashes.
            old[name] = capture(tmp,tmp,'old',name)
            trials[name] = capture(tmp,tmp,'trial',name)
            if trials[name]!=capture(tmp,tmp,'trial',name):
                raise ValueError('different repeats')
        report(folder, old, trials, meta)
    crosscheck(folder)
