"""Offline test host. Read-only prior controls. New private model staging per dispatch."""
from pathlib import Path
from unittest.mock import patch
import argparse, tempfile, sys, subprocess, shutil
import build_low as low
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'treatment42'))
import compare as previous
from compare import p,w,b,g,check,matched,stripe,baseline
from pilot import pt,bb,LAB
PROOF='e953b81f5d4b23828e3e1928b0ab56966aa37ed94c3b03b72c63252aad1dfe3c'
OUT=low.OUT

def modules():
    x=low.reference()
    config=g.load(D/'build.json')
    check(g.load(OUT/'build.json')==config and config['builder']==b.sha(Path(low.__file__)) and
          config['rule']==b.sha(D/'lowtap.glsl') and config['base_recipe']==low.STOCK,'low recipe')
    for key,value in config['sources'].items():
        f=OUT/'build/src'/key
        check(b.sha(f)==value and f.read_text()==low.source(x,key),'low source')
    files=config['experimental']
    check(set(files)==set(x.NAMES) and all(b.sha(OUT/'build'/k)==v!=x.EXPECTED[k] for k,v in files.items()),'SPIR-V')
    probe=D/'probe42/result.json'
    check(b.sha(probe)==PROOF,'subgroup record')
    r=g.load(probe)
    wave=g.load(g.EVIDENCE/'wave40b.json')
    check(all(b.sha(probe.parent/k)==v for k,v in r['source'].items()),'probe source')
    check((r['runs'],r['groups'],r['waves'],r['lanes'],r['active'])==(2,260,520,16640,8397)
          and all(r[k]==wave[v+'_sha256'] for k,v in [('icd','icd'),('device','driver'),('llvm','llvm')])
          and r['modules']==files and 'operations=0x6ff need=0x19' in r['features'][0],'subgroup coverage')
    return files

def setup(model,letter,create):
    check(model in g.MODELS and letter in ('a','b'),'model/trial')
    items=modules()
    jobs=p.jobs()
    # Revalidate the exact existing stock files, IL overlays and warmed cache.
    existing,env,info=bb.preflight(LAB,'recipient42_'+model+'a',model,jobs,False)
    check(all(k in ('chime','aralik','spar') for k,_,_,_ in jobs),'V4 only')
    folder=OUT/(model+'-'+letter)
    if create:
        folder.mkdir()
        w.save(folder/'icd.json',g.load(existing/'icd.json'))
    check(folder.resolve()==folder and b.sha(folder/'icd.json')==g.load(g.EVIDENCE/'wave40b.json')['icd_sha256'],'ICD')
    env['TMPDIR']=str(folder)
    env['VK_ICD_FILENAMES']=env['VK_DRIVER_FILES']=str(folder/'icd.json')
    args=info['argv']
    args[1]='{private-model-root}'
    for i,(*_,tag) in enumerate(jobs):
        args[6+i*4]=str(folder/(tag+'.rgba'))
    info.update(overlay=items,proof=PROOF,trial=letter,code=b.sha(Path(__file__)),recipe=b.sha(D/'build.json'))
    return folder,env,info

def verify_tree(root,stock,info):
    permitted={(pt.BASE/n).as_posix():v for n,v in info['overlay'].items()}
    pt.assets.check_tree(stock,info['model'],runtime=True)
    a,z=pt.inventory(stock),pt.inventory(root)
    check(all(a[0][(pt.BASE/n).as_posix()]==v for n,v in pt.b.EXPECTED.items()),'wrong stock')
    pt.check_sets(a,z,permitted)
    weight,sha=pt.assets.MODELS[info['model']]
    check(b.sha(root/pt.assets.BASE/weight)==sha==info['weight'],'weight mismatch')
    return z[0]

def launch(folder,env,info):
    stock=LAB/'assets'/info['model']
    w.save(folder/'launch.json',info)
    def stage(src,dst):
        relative=Path(src).relative_to(stock)
        if relative.parent==pt.BASE and relative.name in info['overlay']:
            src=OUT/'build'/relative.name
        return shutil.copyfile(src,dst)
    # Only this newly created temporary input tree expires. Keep captures, hashes and logs.
    with tempfile.TemporaryDirectory(dir=folder,prefix='inputs-') as temp:
        root=Path(temp)/'assets'
        shutil.copytree(stock,root,copy_function=stage,ignore=shutil.ignore_patterns('pipeline-rdna2.cache'))
        manifest=verify_tree(root,stock,info)
        cmd=list(info['argv'])
        cmd[1]=str(root)
        w.save(folder/'actual.json',dict(argv=cmd,files=manifest))
        with patch.object(pt,'OUT',OUT), (folder/'run.log').open('xb') as f, pt.watch(root) as opened:
            code=subprocess.run(['stdbuf','-oL','-eL',*cmd],cwd=folder,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
        w.save(folder/'opened.json',opened)
        with (folder/'status').open('x') as f:f.write(str(code)+'\n')
        check(verify_tree(root,stock,info)==manifest,'changed inputs')
        w.save(folder/'postflight.json',dict(actual=b.sha(folder/'actual.json'),status=code,
             log=b.sha(folder/'run.log'),opened=b.sha(folder/'opened.json')))

def read(model,letter,execute=False):
    folder,env,info=setup(model,letter,execute)
    if execute:
        launch(folder,env,info)
        check(setup(model,letter,False)[2]==info,'postflight')
    check(g.load(folder/'launch.json')==info,'launch mismatch')
    actual=g.load(folder/'actual.json')
    cmd=list(actual['argv'])
    where=Path(cmd[1])
    check(where.parent.parent==folder and where.name=='assets' and where.parent.name.startswith('inputs-'),'input root')
    cmd[1]='{private-model-root}'
    expected=pt.inventory(LAB/'assets'/model)[0]
    expected.update({(pt.BASE/n).as_posix():v for n,v in info['overlay'].items()})
    check(cmd==info['argv'] and actual['files']==expected,'private inputs')
    log=folder/'run.log'
    status=int((folder/'status').read_text())
    proof=dict(actual=b.sha(folder/'actual.json'),status=status,log=b.sha(log),opened=b.sha(folder/'opened.json'))
    check(g.load(folder/'postflight.json')==proof,'postflight identity')
    results=bb.validate_log(log.read_text(),status,model,p.jobs())
    opened=g.load(folder/'opened.json')
    with patch.object(pt,'bindings',return_value=info['overlay']):
        selection=pt.selection(opened,env,model)
    rows={k:dict(method=m,power=power,scene=scene,**bb.raw_info(folder/(k+'.rgba'),counts))
          for (m,power,scene,k),(counts,_) in zip(p.jobs(),results,strict=True)}
    record=dict(model=model,trial=letter,launch=info,proof=proof,selection=selection,blocks=rows)
    w.save(folder/'record.json',record)
    return folder,record

def prove(model):
    a,z=[read(model,t) for t in 'ab']
    proof=p.check_pair(a,z)
    w.save(D/(model+'-pilot.json'),proof)
    return a[0],proof

def compare(model,power):
    base,proof=prove(model)
    method=next(k for k,v in p.METHODS if v==power)
    refs={}
    pairs=[]
    for name in ('v3',method):
        both=[baseline(model,name,power,scene) for scene in ('stripe','bare')]
        refs[name]=[x[1] for x in both]
        pairs.append((name,*[x[0] for x in both]))
    pairs.append(('lowtap',base/(method+'_stripe.rgba'),base/(method+'_bare.rgba')))
    raw={k:stripe.read_rgba(a)[0].astype('i4') for k,a,_ in pairs}
    return dict(model=model,method=method,power=power,pilot=b.sha(D/(model+'-pilot.json')),reference=refs,
                exposure=stripe.run(model,pairs),wall={k:matched.measure(x,raw['v3']) for k,x in raw.items()})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    parser.add_argument('step',choices=('a','b','verify','1','2','3'))
    parser.add_argument('--execute',action='store_true')
    a=parser.parse_args()
    if a.step in ('a','b'): print(read(a.model,a.step,a.execute)[1]['selection'])
    elif a.step=='verify':
        check(not a.execute,'no execution')
        prove(a.model)
    else:
        check(not a.execute,'score only')
        w.save(D/(a.model+'-'+a.step+'-score.json'),compare(a.model,a.step))
