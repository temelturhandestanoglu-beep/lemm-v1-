"""Optional single-factor transfer test. Never modifies the distributable/locked package."""
from pathlib import Path
import json, shutil, subprocess as sp, argparse
import numpy as np
import game_deps as g, installer, trials
from game.instrument import wire
from game.proof import floats,codes

def curve():
    code=np.arange(256,dtype='f8')/255
    return np.where(code<=.04045,code/12.92,((code+.055)/1.055)**2.4).astype('f')

def filter_source(original):
    prefix,body=original.split('inline std::string fast_shader')
    old='vec3 lin(vec3 u){return mix(u/12.92,pow((u+0.055)/1.055,vec3(2.4)),greaterThan(u,vec3(0.04045)));}'
    new='''uniform float transfer[256];
vec3 lin(vec3 u){ivec3 z=ivec3(u*255.+.5);return vec3(transfer[z.r],transfer[z.g],transfer[z.b]);}'''
    pos='if(i&&g){'
    assert body.count(pos)==body.count(old)==1
    values=','.join('%.10ef'%v for v in curve())
    init='if(!g){const GLfloat lin8[]={'+values+'};glUniform1fv(glGetUniformLocation(p,"transfer[0]"),256,lin8);}'
    return prefix+'inline std::string fast_shader'+body.replace(old,new).replace(pos,init+pos)

def build(root):
    src=root/'game'
    src.mkdir()
    (root/'runtime').mkdir()
    for f in ('game/bridge.cpp','game/target.h','runtime/model.h'):
        shutil.copyfile(g.G2/f,root/f)
    (src/'filter.h').write_text(filter_source((g.G2/'game/filter.h').read_text()))
    tree=root/'client'
    shutil.copytree(g.ROOT/'upstream',tree)
    wire(tree)
    e=g.env(g.ROOT,root/'builder')
    sp.run(['g++','-std=c++17','-Wall','-O3','-c',src/'bridge.cpp','-o',tree/'nr.o'],env=e,check=True)
    return g.build(g.ROOT,tree,'nr.o -lstdc++ -l:libX11.so.6')

def checks(data):
    import evaluate2 as ev
    net=ev.fast.decode((ev.MODELS/'fast.g2').read_bytes())
    fn=lambda x:ev.spatial.predict(net,x)
    a=lambda x:fn(floats(codes(x)))
    b=lambda x:fn(curve()[codes(x)])
    test=np.arange(256)
    d=dict(code_max=int(abs(codes(curve())-test).max()),linear_max=float(abs(curve()-floats(test)).max()),scenes={})
    for k,f in [('A',a),('B',b)]:
        s=ev.phase2.sweep(f)
        d[k]={m:s[m] for m in ('bright_peak','dark_peak','phase_max','period_max')}
    for p in sorted((data/'dev').glob('*.npz')):
        source=ev.fit2.npz(p)
        x,x0=source['x'],source['x0']
        row={}
        for k,f in [('A',a),('B',b)]:
            r=ev.measure2.score(source,f(x),f(x0))
            row[k]={m:r[m] for m in ('mae','texture','ghost1','reverse1','ghost2','reverse2','surface_jump23','surface_jump23_n')}
        row['max']=float(abs(b(x)-a(x)).max())
        d['scenes'][p.stem]=row
    if len(d['scenes'])!=4 or d['code_max'] or d['linear_max']>1e-5:raise ValueError('curve')
    return d

def play(root):
    installer.audit()
    ab={'A':installer.LIVE/'neverball-g2','B':root/'client/neverball'}
    model=installer.standard_model()
    data={'proof':{},'timings':{}}
    with g.display(g.env(g.ROOT,root/'server'),root/'xvfb',900,680) as display:
        for level in ('easy','fence'):
            folder=root/level
            trials.run(ab['B'],model,folder,route=3,level='map-easy/'+level,private_display=display)
            data['proof'][level]=trials.confirm(folder,model,installer.LIVE/'g2cpu')
        for i,order in enumerate(('AB','BA','AB')):
            for label in order:
                name=label+str(i+1)
                r=trials.run(ab[label],model,root/name,route=2,size=(800,600),seconds=5,
                      minimum=265,private_display=display)
                if r['steady']['frames']<120 or r['counts']['missed'] or r['errors']:raise ValueError('short')
                data['timings'][name]=r
    return data

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('job',choices=['prepare','run'])
    parser.add_argument('folder',type=Path)
    parser.add_argument('--data',type=Path,default=g.WORK/'ray2')
    args=parser.parse_args()
    root=g.private(args.folder)
    if args.job=='prepare':
        root.mkdir(exist_ok=False)
        result=checks(g.private(args.data))
        result['binary']=installer.sha(build(root))
    else:
        with installer.locked(False):
            result=play(root)
    with (root/(args.job+'.json')).open('x') as dest:
        json.dump(result,dest,indent=2,allow_nan=False)
