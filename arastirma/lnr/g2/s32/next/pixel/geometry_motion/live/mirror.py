"""Dual-target same-pose mirror occlusion diagnostic. Separate from frozen D16."""
from pathlib import Path
import argparse,tempfile
import unified
from gprobe import WORK,sha,screen,need,read_geo,proof,save,g,np
from gplay import unique

def components():
    e=unified.components()
    e.WORK=WORK/'mirror-build'
    e.SETTINGS.update(mirror=sha(Path(__file__)),mode='dual diagnostic, mirror invalid')
    old=e.wire_local
    def mirror(tree):
        old(tree)
        f=tree/'ball/game_draw.c'
        key='            game_refl_all (&rend, gd);'
        f.write_text(unique(f.read_text(),key,'''            geo_group(-1);
            geo_group(1000000);
            game_refl_all (&rend, gd);
            geo_group(-2);'''))
    e.wire_local=mirror
    def sources(model,label):
        source=unified.sources(model,label)
        f='game/filter.h'
        source[f]=unique(source[f],'void dump(int frame){\n        if(!trace||building!=frame)return;',
           'void dump(int frame,bool before=false){\n        if(!trace||building!=frame)return;\n        if(before)frame=-frame;')
        source[f]=unique(source[f],'inline Geo geo;', 'inline Geo geo,baseline;')
        f='game/bridge.cpp'
        text=source[f]
        # Diagnostic copy skips exactly one new group. Both receive the same GL
        # state, VBO, viewport, pose and history swap, with identical input X.
        for call in ['init(diagnose!=0)','resize(width,height)','begin(frame)','release()']:
            old='g2::geo.'+call+';'
            if old not in text:raise ValueError(old)
            text=text.replace(old,old+'g2::baseline.'+call+';')
        text=unique(text,'g2::geo.mesh(vbo,n,kind);','''g2::geo.mesh(vbo,n,kind);
            if(g2::geo.group!=1000000){
                g2::baseline.group=g2::geo.group;
                g2::baseline.mesh(vbo,n,kind);
            }''')
        text=unique(text,'g2::geo.dump(frame);','g2::geo.dump(frame);g2::baseline.dump(frame,true);')
        text=unique(text,'g2::geo.commit(frame);','{g2::geo.commit(frame);g2::baseline.commit(frame);}')
        text=text.replace('g2::geo.invalidate();','{g2::geo.invalidate();g2::baseline.invalidate();}')
        source[f]=text
        return source
    e.local_sources=sources
    return e

def run(model,out):
    e=components()
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    rows=[]
    for level,ordinal in [('map-tones/bumperoo',24),('map-tones/city',24),
                          ('map-tones/city',52),('map-misc/centrifuge',24)]:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root=Path(tmp)
            folder=root/'run'
            with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',800,600)as display:
                g.launch(home,folder,display,level,ball='orange',route=2,min_play=ordinal,high=ordinal)
            trace=proof.rows(folder)
            chosen=trace[trace['play']==1][ordinal-1]
            f=int(chosen['frame'])
            r=dict(level=level,play=ordinal,frame=f,tick=int(chosen['tick']),
                   trace=sha(folder/'frames.csv'),stage=sha(e.SDK/'stock/data'/(level+'.sol')))
            im={k:proof.load(folder,chosen,k) for k in 'XYZP'}
            r['hashes']={k:sha(folder/f'{f}{k}.rgba')for k in im}
            screen(home,folder,r,im,True,compare=False)
            a,_,old,_,_=read_geo(folder,-f)
            b,_,new,_,_=read_geo(folder,f)
            need(old['sources']['depth']==new['sources']['depth'],'depth drift')
            keep=(b[...,0]>0)
            r['before']=old
            r['rejected']=int(((a[...,0]>0)&~keep).sum())
            r['added']=int(((a[...,0]==0)&keep).sum())
            r['unequal_kept']=int((np.any(a!=b,axis=2)&keep).sum())
            print(level,ordinal,'D',old['D'],new['D'],'Derr',old['mismatch_D'],new['mismatch_D'],
                  'Verr',old['mismatch_V'],new['mismatch_V'],'delta retained',r['unequal_kept'],flush=True)
            rows.append(r)
    need(e.verify(home)==info,'installation drift')
    save(out,dict(model=info['spec']['sha256'],package=info['package'],meta=info['spec'],
          files=info['files'],rows=rows,development=True,accepted=False))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    a=p.parse_args()
    if not a.output.isalnum():raise ValueError('label')
    run(a.model.resolve(),WORK/(a.output+'.json.gz'))
