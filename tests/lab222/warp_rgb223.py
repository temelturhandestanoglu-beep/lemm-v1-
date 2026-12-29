"""Audit three archived WARP results, then isolate Apply RGB math on Vulkan.

Usage: python3 -B tests/lab222/warp_rgb223.py ARCHIVES OUT RENK-ONKAYIT.md
Requires the edge_vk223 toolchain and pinned 2.1.22 archive. No Windows
executables run here. A WARP device removal remains an unmeasured cell.
"""
import csv
import gzip
import json
from pathlib import Path
import sys
import zipfile

import numpy as np

import warp223 as wp
from edge_vk223 import DXBC, PACKAGE, DLL, run, sha
from halo223 import SHAPES, WIDTHS, controls, score, synthetic, ydiff

PIN = '98aa61f50566c1b8bfcede6d6985cda9ca2460a9f2eecbc2a1684aa87b5100e0'
REF = 'a3450277e93e2dac44de3e3a7050d3bc60272aad'
RECORDS = {
    '18184871085':'5057d0a3b9ed02671a6912f8f194357d46f06df008c1a814b4316fe48e9180cc',
    '18183258454':'d0e433a826d872d3969bb3f4f8f9b21b80b7fa86cbe9d0b8b0f67e2476354720',
    '18182879951':'29ce3716d4f12024f1ef8cad9080ec7b03e0d49f9b63a10b017a052b2036cfbc'}
SEED = 1162047
NORMAL = ('product','A','B','C','D')


def archives(folder, proof):
    results = {}
    for name,digest in RECORDS.items():
        packed = folder/(name+'.zip')
        if packed.exists():
            with zipfile.ZipFile(packed) as handle:
                blob = handle.read('warp223.json')
        else:
            blob = gzip.decompress((folder/(name+'.json.gz')).read_bytes())
        wp.require(sha(blob)==digest, name+' unrecognized record')
        doc = json.loads(blob)
        wp.require(doc['source']==REF and doc['harness']==sha(wp.harness().encode()), 'fixture drift')
        for label in wp.LABELS:
            head,shader = wp.trial(label)
            build = doc['builds'][label]
            wp.require(sha(head.encode())==build['header'] and sha(shader.encode())==build['hlsl'],
                       'shader drift '+label)
        ok,missing = [],[]
        for key,item in doc['runs'].items():
            a,b = item['attempts']
            wp.require(a['dxbc']==b['dxbc'], 'different shader '+key)
            if item['playback']=='PASS':
                wp.require(a['output']==b['output']==item['first']==item['repeat'] and
                           a['readbacks']==b['readbacks']==len(item['cases'])==29, 'repeat '+key)
                ok.append(key)
            else:
                for t in (a,b):
                    wp.require(t['readbacks']==0 and 'frame=0 submit' in t['log'] and
                               any('removed=0x887a0005' in line and 'completed=18446744073709551615' in line
                                   for line in t['log']), 'unexpected failure '+key)
                missing.append(key)
        results[name] = doc['runs']
        proof[name] = dict(raw=digest, host=doc['host'],driver=doc['driver'],dlls=doc['runtime_dlls'],
                           complete=len(ok),unmeasured=missing,verifiedFrames=0)
    return results


def samples(bits,dev):
    if dev:
        yield from wp.cases(bits)
    else:
        for shape in SHAPES:
            for index,width in enumerate(WIDTHS):
                for side in (0,1):
                    yield f'{shape}-{width}-{side}', *synthetic(
                        SEED,f'sdr{bits}',shape,width,side,1,1,index%2,int(index%4<2))
        yield from controls(SEED)


def batch(bits,dev,proof):
    rows = list(samples(bits,dev))
    wp.require(len(rows)==(29 if dev else 101), 'scene count')
    keys,f,c,u,m,d = zip(*rows)
    f,c,u = (np.stack(v) for v in (f,c,u))
    for i,mask in enumerate(m):
        f[i,...,3] = np.where(d[i]<0 if mask.any() else f[i,...,0]<.4, .25,.75)
    # Shader loads return UNORM codes in float. Targets for the primary
    # evaluation stay nearest FP16, as in the original Windows records.
    scale = np.array([(1<<bits)-1]*3+[255 if bits==8 else 3],dtype='f')
    f,c,u = [np.rint(a*scale)/scale for a in (f,c,u)]
    proof['inputs'] = dict(F=sha(f.tobytes()),C=sha(c.tobytes()),U=sha(u.tobytes()),
                           masks=sha(np.stack(m).tobytes()))
    return keys,f,c,u,m,d


def trunc(a):
    wp.require(np.isfinite(a).all() and (a>=0).all(), 'positive SDR required')
    nearest = a.astype('<f2')
    return np.where(nearest>a,np.nextafter(nearest,np.float16(0)),nearest)


def replay(f, u, label, entry, proof, rgb=False):
    hlsl = wp.trial(label)[1]
    if rgb:
        hlsl = wp.replace(hlsl,'''  float before=dot(a.rgb,luma),after=dot(EdgeLine(int2(id.xy),f,a.rgb,false),luma);
  e*=lerp(after/max(before,1e-4),1,hudMix);''','''  float3 q=EdgeLine(int2(id.xy),f,a.rgb,false);
  e-=min(max(e,0.),max(a.rgb-q,0.)*(1.-hudMix));''')
    program = 'dxbc' if label=='product' and not rgb else hlsl
    meta = {}
    first = run(f,u,shader=program,entry=entry,metadata=meta)
    second = run(f,u,shader=program,entry=entry)
    wp.require(first.tobytes()==second.tobytes(), 'non-repeatable FP32 output')
    wp.require(first[...,3].tobytes()==u[...,3].tobytes(), 'changed FP32 alpha')
    val = trunc(first)
    spec = proof.setdefault('runtime', {k:meta[k] for k in ['device','runner_sha256','store']})
    wp.require(all(meta[k]==spec[k] for k in spec), 'different runtime')
    proof['programs'][label+'-'+('RGB' if rgb else entry)] = dict(
        source=meta['shader_sha256'],spirv=meta['spirv_sha256'],fp32=meta['output_sha256'],
        fp16=sha(val.tobytes()))
    return val


def original_decision(r):
    # Exact a3450277 conditions. The current scorer adds three more gates.
    return int(not (r['new_dark'] or r['spill'] or r['alpha']) and
               r['KH']<=.1*r['BH'] and r['KE']<=.1*r['BE'] and r['KD']<=r['BD'] and
               r['Krgb']<=r['Brgb'] and r['Kpeak']<=r['Bpeak'] and
               r['Karea']<=r['Barea'] and r['Kspan']<=r['Bspan'] and
               r['Kp95']<=r['Bp95'] and r['Kp99']<=r['Bp99'])


def measured(c,u,b,k,m,d):
    return score(*(v.astype('f') for v in (c,u,b,k)),m,d)


def validate(data,entry,bits,label,b,k,records,proof):
    keys,f,c,u,m,d = data
    key = f'{label}-{entry}-{bits}'
    ref = list(records.values())[0][key]
    digest = sha(k.tobytes())
    if label=='product':
        wp.require(ref['attempts'][0]['dxbc']==DXBC[entry][2], 'different embedded program')
    for name,runs in records.items():
        cell = runs[key]
        wp.require(cell['attempts'][0]['dxbc']==ref['attempts'][0]['dxbc'], 'unmatched DXBC')
        if cell['playback']!='PASS':
            continue
        wp.require(cell['first']==digest and cell['cases']==ref['cases'], 'different readback '+key)
        proof['archives'][name]['verifiedFrames'] += len(keys)
    for i,r in enumerate(ref['cases']):
        frame = wp.pack(f[i],bits)[0]
        raw,answer = wp.pack(u[i],bits)
        target = wp.pack(c[i],bits)[1]
        wp.require(r['scene']==keys[i] and r['index']==i and r['frame']==sha(frame)
                   and r['answer']==sha(raw) and r['target']==sha(target.tobytes())
                   and r['mask']==sha(m[i].tobytes()) and r['injected_pixels']==m[i].sum()
                   and r['output']==sha(k[i].tobytes()), 'different scene '+key)
        metrics = measured(target,answer,b[i],k[i],m[i],d[i])
        wp.require(original_decision(r)==original_decision(metrics)==r['accepted'] and
                   metrics['accepted']<=r['accepted'], 'original gate mismatch '+key)
        added = ['new_light','clean_to_error','UcolumnSpan','BcolumnSpan','KcolumnSpan']
        proof['gateRows'].append(dict(program=label,entry=entry,bits=bits,scene=keys[i],
                                      original=r['accepted'],strict=metrics['accepted'],
                                      **{a:metrics[a] for a in added}))
        for name,v in metrics.items():
            if name in added or name=='accepted':
                continue
            if isinstance(v,(float,np.floating)):
                proof['maxFloatDifference'] = max(proof['maxFloatDifference'],abs(v-r[name]))
            else:
                wp.require(v==r[name], 'different decision or count '+key+' '+name)
        wp.require(r['changed']==np.any(b[i]!=k[i],axis=-1).sum(), 'changed count')
        for name,value in [('peak_vs_product',b[i]),('peak_vs_input',answer)]:
            wp.require(r[name]==float(np.abs(k[i].astype('f')-value.astype('f')).max()),'peak '+key)
        proof['verifiedCases'] += 1


def delta(x,c,b,m):
    y = ydiff(x,c)
    dark = y<np.minimum(ydiff(b,c),0.)
    light = y>np.maximum(ydiff(b,c),0.)
    clean = np.all(b==c,axis=-1)
    rgb = np.abs(x[...,:3].astype('d')-c[...,:3])
    changed = rgb.any(axis=-1)
    return dict(H=np.maximum(y,0).sum(),D=np.maximum(-y,0).sum(),E=abs(y).sum(),
                newDark=int(dark.sum()),newLight=int(light.sum()),cleanToError=int((changed&clean).sum()),
                changed=int(changed.sum()),outside=int(changed[~m].sum()),
                rgb=rgb.sum(),maxRGB=rgb.max())


def analyze(data,dev,bits,proof,report):
    keys,f,c,u,m,d = data
    old,changed = {},{}
    clean = replay(f,c,'product','Apply',proof)
    proof['clean'] = proof['programs'].pop('product-Apply')
    for label in (wp.LABELS if dev else NORMAL):
        for entry in wp.MODES:
            k = replay(f,u,label,entry,proof)
            old[label,entry] = k
            if dev:
                validate(data,entry,bits,label,old['product',entry],k,report['runs'],report)
        if label in NORMAL:
            changed[label] = replay(f,u,label,'Apply',proof,True)
        else:
            for entry in wp.MODES:
                wp.require(old[label,entry].tobytes()==old[label[0],entry].tobytes(),'unroll drift')
    b = old['product','Apply']
    for label in NORMAL:
        for i,key in enumerate(keys):
            s = old[label,'Surface'][i]
            orig = old[label,'Apply'][i]
            trial = changed[label][i]
            selected = ('straight-4-0',) if dev else ('curve-16-0','emissive-edit')
            if label=='B' and bits==8 and key in selected:
                report['pictures'][key]=(clean[i],b[i],orig,trial)
            if not m[i].any():
                wp.require(b[i].tobytes()==clean[i].tobytes(), 'different clean control')
            primary = measured(c[i].astype('f2'),u[i].astype('f2'),b[i],trial,m[i],d[i])
            original = measured(c[i].astype('f2'),u[i].astype('f2'),b[i],orig,m[i],d[i])
            wp.require(primary['accepted']<=original_decision(primary) and
                       original['accepted']<=original_decision(original), 'weakened scorer')
            row = dict(seed=22301 if dev else SEED,bits=bits,program=label,scene=key,
                       injected=int(m[i].sum()),oldAccepted=original_decision(original),
                       oldStrict=original['accepted'],trialOriginal=original_decision(primary), **primary)
            for prefix,x in [('old',orig),('rgb',trial),('surface',s),('ref',b[i])]:
                row.update({prefix+'_'+k:v for k,v in delta(x,clean[i],b[i],m[i]).items()})
            row.update(old_vs_surface=int(np.any(orig!=s,axis=-1).sum()),
                       rgb_vs_surface=int(np.any(trial!=s,axis=-1).sum()),
                       old_vs_rgb=int(np.any(trial!=orig,axis=-1).sum()))
            yield row


def figure(out, pictures):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes = plt.subplots(3,6,figsize=(13.6,6.1))
    fig.subplots_adjust(left=.045,right=.99,top=.82,bottom=.13,wspace=.07,hspace=.18)
    fig.suptitle('Apply   ·   B adayı   ·   SDR8   ·   görüntü ve mavi kanal sapması',fontsize=15,y=.96)
    headings = ['Temiz ürün','2.1.22','Önceki Apply','Kanal deneyi','Önceki fark','Yeni fark']
    for ax,name in zip(axes[0],headings):
        ax.set_title(name,fontsize=10,pad=9)
    rows = []
    for i,(key,title) in enumerate([('straight-4-0','Düz, 4 px'),('curve-16-0','Eğri, 16 px'),('emissive-edit','Emisyon')]):
        target,base,old,rgb = pictures[key]
        values = [target,base,old,rgb]
        for x in range(97):
            row = dict(scene=key,x=x,y=32)
            for label,data in zip(('clean','product','previous','trial'),values):
                for channel,v in zip('RGB',data[32,x]):
                    row[label+'_'+channel]=float(v)*255
            rows.append(row)
        xyz = [a[9:55,17:81,:3].astype('d') for a in values]
        for j,a in enumerate(axes[i]):
            if j<4:
                a.imshow(xyz[j],interpolation='nearest')
            else:
                diff = (xyz[j-2]-xyz[0])[...,2]*255
                a.imshow(diff,cmap='RdBu_r',vmin=-15,vmax=15,interpolation='nearest')
            a.set(xticks=[],yticks=[])
            for sp in a.spines.values():
                sp.set_visible(False)
        axes[i,0].set_ylabel(title,fontsize=10)
    fig.text(.05,.065,'64 × 46 piksel kesit. İlk satır 22301, diğer satırlar 1162047. Temiz ürün, aynı işlemden geçen temiz girişin çıkışıdır.',fontsize=10)
    fig.text(.05,.028,'Sağdaki iki sütunda mavi kanalın temiz ürüne göre farkı var. Mavi azalmayı, kırmızı artışı gösterir. Doyum ±15 SDR kodu.',fontsize=10)
    fig.savefig(out/'kanal.png',dpi=144)
    plt.close(fig)
    with (out/'kanal.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main(packed, out, plan):
    wp.require(sha(plan.read_bytes())==PIN, 'different preregistration')
    out.mkdir(parents=True,exist_ok=True)
    report = dict(plan=PIN,tool=sha(Path(__file__).read_bytes()),source=REF,archives={},
                  scorer=sha((wp.LAB/'halo223.py').read_bytes()),gateRows=[],pictures={},
                  package=PACKAGE,dll=DLL,
                  verifiedCases=0,maxFloatDifference=0.,repeats=2)
    report['runs'] = archives(packed,report['archives'])
    rows = []
    for dev in (True,False):
        for bits in (8,10):
            proof = report[('development' if dev else 'separate')+str(bits)] = dict(programs={})
            data = batch(bits,dev,proof)
            rows.extend(analyze(data,dev,bits,proof,report))
            print(dev,bits,'total rows',len(rows),flush=True)
    report.pop('runs')
    figure(out,report.pop('pictures'))
    report['figure'] = sha((out/'kanal.png').read_bytes())
    report['profiles'] = sha((out/'kanal.csv').read_bytes())
    gates = report.pop('gateRows')
    report['archivedOriginal'] = sum(x['original'] for x in gates)
    report['archivedStrict'] = sum(x['strict'] for x in gates)
    gate_path = out/'gates.csv'
    with gate_path.open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(gates[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(gates)
    report['gates'] = sha(gate_path.read_bytes())
    csv_path = out/'rgb.csv'
    with csv_path.open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report['trialOriginal'] = sum(r['trialOriginal'] for r in rows)
    report['rawAccepted'] = sum(r['accepted'] for r in rows)
    report['csv'] = sha(csv_path.read_bytes())
    (out/'rgb.json').write_text(json.dumps(report,indent=2,default=lambda x:x.item(),allow_nan=False)+'\n')
    print('original cases',report['verifiedCases'],'max float difference',report['maxFloatDifference'],
          'trial cases accepted',report['rawAccepted'],'of',len(rows))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
