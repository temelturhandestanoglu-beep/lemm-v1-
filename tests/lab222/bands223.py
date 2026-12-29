"""Isolated pre-band experiment. Never changes files in the product tree."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
import model_side223 as base
from origin223 import once, sha, UP, W, H, REF

PLAN='a78941983bd7c8bbf6fb1d40f91a2465f484f43901cf9821604276e60c634d17'
MODEL=base.EVIDENCE.parent/'model'
HERE=Path(__file__).resolve().parent
LOCKED={'band': 'bbe60438c73d91c70758c28c29bebb43a19403dbae1177dd3fdbd3194f218bf1', 'compose': 'ccc947bd3f95c9a84f0384cad7966f903382db89b4855f0f3c8dd7c73b7f03cc'}


def build(tmp):
    root=UP/'windows/shaders/renodx'
    out=tmp/'candidate'
    shutil.copytree(tmp/'spv',out)
    header=tmp/'look_common.hlsli'
    source=(root/header.name).read_text()
    algorithm=(HERE/'bands223.hlsli').read_text()
    marker='Edit ReadEdit(int2 pixel)'
    edited=once(source,marker,algorithm+'\n'+marker)
    edited=once(edited,'x.n = SrgbDecode(Neural.Load(int3(pixel, 0)).rgb);',
                'x.n = SrgbDecode(CleanEdit223(pixel));')
    meta={'algorithm':sha(algorithm.encode()),'base':sha(source.encode()),'original':{},'candidate':{}}
    for stage in ('band','compose'):
        name='look_'+stage
        wrapper=tmp/('vk_'+name+'.comp.slang')
        path=tmp/(name+'.cs_5_1.hlsl')
        shutil.copyfile(root/path.name,path)
        wrapper.write_text('#define RENODX_VULKAN 1\n#include "'+path.name+'"\n')
        spirv=out/('renodx_'+name+'.spv')
        for kind,code in [('original',source),('candidate',edited)]:
            header.write_text(code)
            subprocess.run(['slangc',wrapper,'-I',root,'-target','spirv','-profile','glsl_460',
                            '-entry','main','-stage','compute','-O2','-o',spirv],check=True)
            subprocess.run(['spirv-val','--target-env','vulkan1.3',spirv],check=True)
            meta[kind][stage]=sha(spirv.read_bytes())
        if meta['original'][stage]!=sha((tmp/'spv'/spirv.name).read_bytes()) or meta['candidate'][stage]==meta['original'][stage]:
            raise ValueError(('stale or incorrect build',stage,meta))
    print(meta,flush=True)
    return meta


def blind(tmp,trace):
    rng=np.random.default_rng(681209)
    y,x=np.indices((H,W))
    sine=np.floor(rng.uniform(27,39)+rng.uniform(6,9)*np.sin(x[0]/rng.uniform(10.,14.))).astype(int)
    kink=np.floor(rng.uniform(47,54)+rng.uniform(.4,.6)*abs(y[:,0]-rng.integers(28,45))).astype(int)
    steps=rng.integers(51,56)+(y[:,0]//rng.integers(8,13))*rng.integers(2,5)
    bowl=np.floor(rng.uniform(38,49)+rng.uniform(.016,.024)*(y[:,0]-rng.integers(28,44))**2).astype(int)
    noisy=np.floor(rng.integers(45,57)+rng.uniform(.38,.51)*y[:,0]).astype(int)
    kernel=(tmp/'probe.comp').read_text().split('    // A small chromatic')[0]
    names,plans={},[]
    trace.update(seed=681209,scenes={})
    roi=np.ones((H,W),bool)
    for key,edge,dist,sign,lo,hi,dose in [
            ('sine',sine,y-sine[None,:],'p.y-edge[p.x]',-3,0,'.055'),
            ('kink',kink,kink[:,None]-x,'edge[p.y]-p.x',0,7,'.090'),
            ('steps',steps,x-steps[:,None],'p.x-edge[p.y]',-12,0,'.140*float(d+13)/12.'),
            ('bowl',bowl,x-bowl[:,None],'p.x-edge[p.y]',0,4,'.105'),
            ('texture',noisy,x-noisy[:,None],'p.x-edge[p.y]',-2,0,'.075')]:
        colors=rng.integers(25,76,3),rng.integers(155,181,3)
        edits=rng.integers(4,14,(2,3))
        rim=rng.integers([229,201,116],[255,229,172],3)
        frame=np.where(dist[...,None]<0,*colors)
        if key=='texture':
            frame=frame+rng.integers(-3,4,frame.shape)
        frame=frame.astype('u1')
        lit=frame.copy()
        lit[dist==-1]=rim
        def rgb(v):
            return ','.join(map(str,v))
        common=kernel+f"""
    const int edge[{len(edge)}] = int[{len(edge)}]({rgb(edge)});
    int d = {sign};
    vec3 edit = (x.g<.49 ? vec3({rgb(edits[0])}) : vec3({rgb(edits[1])}))/512.;
    float light = 0.;
"""
        clean=key+'_clean'
        trace['scenes'][key]=dict(colors=[a.tolist() for a in colors],editsOver512=edits.tolist(),
                                  rim=rim.tolist(),edge=edge.tolist(),normal=sign,rangeExcl=[lo,hi],dose=dose)
        for kind,pic,delta,band in [
                ('clean',frame,'',~roi),
                ('positive',frame,f'if (d>={lo} && d<{hi}) light={dose};',(dist>=lo)&(dist<hi)),
                ('negative',frame,'if (d==0) light=-.08;',dist==0),
                ('rim',lit,'',dist==-1)]:
            name=key+'_'+kind
            code=common+'    '+delta+"""
    imageStore(dst,p,vec4(clamp(x.rgb+edit+light,0.,1.),x.a));
}
"""
            base.stimulus(tmp,name,pic,code)
            names[name]=pic
            plans.append((key,kind,name,name if kind=='rim' else clean,roi,band))
            if kind=='positive':
                plans.append((key,'wanted',name,name,roi,band))
    return names,plans


def plot(tmp,out,names,trace):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from halo223 import WEIGHTS
    fig,axes=plt.subplots(5,5,figsize=(13.8,8.1),gridspec_kw={'width_ratios':[1.1,1.1,1.1,1.1,1.75]})
    fig.subplots_adjust(top=.86,left=.07,right=.98,bottom=.1,wspace=.16,hspace=.18)
    fig.suptitle('Görünüm süzgeci öncesi    ·    Full N, Sade 3,00    ·    bağımsız sınav 681209',
                 fontsize=15,y=.975)
    for j,title in enumerate(['Temiz hedef','2.1.22','Deney','Deney − hedef','Merkezden geçen kesit']):
        axes[0,j].set_title(title,fontsize=11,pad=10)
    rows=[]
    for i,(key,title) in enumerate(zip(trace['scenes'],
            ['Sinüs, 3 px','Kırık, 7 px','Basamak, 12 px','İçbükey, 4 px','Doku, 2 px'],strict=True)):
        def image(folder,kind):
            tag=key+'_'+kind
            return base.hold.read(tmp/folder/tag,names[tag])[2,1,3,0][3]
        c=image('released','clean')
        b=image('released','positive')
        k=image('trial','positive')
        db=(b.astype('d')-c)@WEIGHTS
        dk=(k.astype('d')-c)@WEIGHTS
        axes[i,0].set_ylabel(title,fontsize=10)
        for j,v in enumerate([c,b,k,dk]):
            a=axes[i,j]
            if j==3:
                a.imshow(v,cmap='RdBu_r',vmin=-40,vmax=40,interpolation='nearest')
            else:
                a.imshow(v,interpolation='nearest')
            a.set(xticks=[],yticks=[])
        vertical=key=='sine'
        index=W//2 if vertical else H//2
        centre=trace['scenes'][key]['edge'][index]
        coords=np.arange(centre-18,centre+19)
        ax=axes[i,4]
        for v,color,label in [(db,'#bb432f','B − C'),(dk,'#095f89','K − C')]:
            a=v[coords,index] if vertical else v[index,coords]
            ax.step(coords-centre,a,where='mid',color=color,lw=1.9,label=label)
        ax.grid(axis='y',alpha=.2)
        ax.set(xlim=(-18,18),ylim=(-5,98),yticks=[0,40,80])
        ax.tick_params(labelsize=7)
        if i==0:ax.legend(fontsize=8,loc='upper right')
        if i<4:ax.tick_params(labelbottom=False)
        for t in coords:
            x,y=(index,t) if vertical else (t,index)
            rows.append([key,x,y,db[y,x],dk[y,x],*c[y,x],*b[y,x],*k[y,x]])
    fig.text(.075,.033,'İkame ağ   •   İlk kare   •   Mavi koyulaşma, kırmızı açılma   •   Harita ±40 SDR kodu   •   Kesit ekseni piksel',
             fontsize=10)
    fig.savefig(out/'bands.png',dpi=144)
    plt.close(fig)
    import csv
    with (out/'cut.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['clip','x','y','B_minus_C','K_minus_C']+[a+b for a in 'CBK' for b in 'RGB'])
        writer.writerows(rows)


def run(tmp,out,label):
    base.guard(MODEL/'ONKAYIT.md')
    if sha((MODEL/'BANT-PLAN.md').read_bytes())!=PLAN:
        raise ValueError('protocol')
    base.host(tmp)
    base.compile_renodx(tmp)
    trace=build(tmp)
    if label=='blind':
        if trace['candidate']!=LOCKED:
            raise ValueError('freeze both binaries before opening the new sequences')
        names,plans=blind(tmp,trace)
    elif label=='slope':
        names,plans=base.independent(tmp,trace)
    else:
        names,plans=base.development(tmp)
    for folder in ('released','trial'):
        base.render(tmp,folder,names,trace)
    if label!='blind':
        prior=json.loads((MODEL/('dev2.json' if label=='flat' else 'hold.json')).read_text())
        if trace['released']!=prior['released']:
            raise ValueError('reference capture mismatch')
    for name in names:
        if base.guide_hash(tmp/'released'/name)!=base.guide_hash(tmp/'trial'/name):
            raise ValueError('guide mismatch')
    trace.update(plan=PLAN, source=REF, tool=sha(Path(__file__).read_bytes()), repeats=2,
                 guidePairs=48*len(names), evaluator=sha(Path(base.__file__).read_bytes()),
                 inputs={n:sha(f.tobytes()) for n,f in names.items()},
                 networks={n:sha((tmp/(n+'.spv')).read_bytes()) for n in names})
    rows=base.compare(tmp,names,plans,trace,'trial')
    trace['groups']={}
    for kind in sorted(set(r['kind'] for r in rows)):
        group=[r for r in rows if r['kind']==kind]
        trace['groups'][kind]=dict(passed=sum(r['passed'] for r in group),total=len(group))
    trace['diagnostic']='rejected' if not all(r['passed'] for r in rows) else 'local thresholds only'
    base.write_table(out,label,rows,trace)
    if label=='blind':
        plot(tmp,out,names,trace)
    print(label,trace['diagnostic'],trace['groups'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('split',choices=['flat','slope','blind'])
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK']='1'
    with tempfile.TemporaryDirectory() as scratch:
        run(Path(scratch).resolve(),args.output,args.split)
