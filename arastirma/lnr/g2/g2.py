"""LNR G2 research CLI. The only persistent work area is ./ .work."""
import argparse,hashlib,json,os,platform,shutil,subprocess as sp,sys,tempfile,time
from pathlib import Path
sys.dont_write_bytecode=True
BASE=Path(__file__).resolve().parent
os.chdir(BASE)
import game_deps as g
import installer
WORK=g.WORK
EV=BASE/'evidence'
M=BASE/'models'
CPU=WORK/'build/g2cpu'
VK=WORK/'build/runtime/vk/g2vk'
BASELINE='2b92ae57395e234bce435fd1881e79f4f3779360'
def dump(v):
    if v is not None:print(json.dumps(v,ensure_ascii=False,indent=2,default=str,allow_nan=False))
def load(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def new(prefix):return Path(tempfile.mkdtemp(prefix=prefix+'-',dir=WORK))
def doctor():
    return dict(platform=platform.platform(),python=sys.version.split()[0],
          available={k:bool(shutil.which(k)) for k in ('cc','g++','make','cmake','glslang','glslangValidator','dpkg-deb','xauth','curl','blender','wine','x86_64-w64-mingw32-g++')},
          display=bool(os.getenv('DISPLAY')),render_nodes=[p.name for p in Path('/dev/dri').glob('render*')],
          revision=g.REV,space_GiB=round(shutil.disk_usage(WORK).free/2**30,2),
          portable=installer.LIVE.exists(),models={p.name:digest(p) for p in sorted(M.glob('*.g2'))})
def build(vk):
    cmd=['cmake','-S','.','-B',WORK/'build','-DCMAKE_BUILD_TYPE=Release','-DG2_VULKAN='+('ON' if vk else 'OFF')]
    if vk:
        for var,name in [('LNR_VK_HEADERS','Vulkan_INCLUDE_DIR'),('LNR_VK_LIB','Vulkan_LIBRARY')]:
            if os.getenv(var):cmd+=['-D'+name+'='+os.environ[var]]
    sp.run(cmd,check=True)
    sp.run(['cmake','--build',WORK/'build','-j2'],check=True)
def check_scope():
    def git(*args):
        return sp.check_output(['git',*args],cwd=BASE.parents[2],text=True).strip()
    if not (BASE.parents[2]/'.git').exists():return dict(scope='standalone')
    if git('branch','--show-current')!='arastirma/lnr':raise ValueError('unexpected branch')
    git('merge-base','--is-ancestor',BASELINE,'HEAD')
    for args in [('HEAD',),('--cached',),()]:
        for line in git('diff','--no-renames','--raw',BASELINE,*args).splitlines():
            attr,path=line.split('\t')
            if not attr.startswith(':000000 100644 ') or not attr.endswith(' A') or not path.startswith('arastirma/lnr/g2/'):
                raise ValueError('out of scope '+path)
    for name in git('ls-files','--others','--exclude-standard').splitlines():
        if not name.startswith('arastirma/lnr/g2/'):raise ValueError(name)
    return dict(head=git('rev-parse','HEAD'),base=BASELINE,changes=git('status','--short'))
def verify():
    import holdout,spatial,fast
    result=check_scope()
    lock=holdout.verify()
    for p in M.glob('*.g2'):
        meta=load(p.with_suffix('.json'))
        if digest(p)!=meta['sha256']:raise ValueError(p.name)
        mod=fast if meta['format']=='LNG2-3' else spatial
        net=mod.decode(p.read_bytes())
        if mod.encode(net)!=p.read_bytes() or sum(x.numel() for x in net.parameters())!=meta['params']:raise ValueError('roundtrip')
    for f in ('evidence/checksums.json','checksums.json'):
        manifest=BASE/f
        if manifest.exists():
            for name,v in load(manifest).items():
                p=BASE/name
                if not p.is_file() or p.is_symlink() or digest(p)!=v:raise ValueError(name)
    check_a1='head' in result or (BASE.parent/'model').exists()
    a1files=load(EV/'a1-g2-check.json')['checked_sha256']
    if len(a1files)!=189:raise ValueError('A1 list')
    if check_a1:
        for name,v in a1files.items():
            if digest(BASE.parent/name)!=v:raise ValueError('changed A1 '+name)
    result.update(locked=len(lock['files']),a1=189 if check_a1 else 'standalone, unavailable',game=lock['game_model'],models=sorted(p.name for p in M.glob('*.g2')))
    if installer.LIVE.exists():installer.audit()
    return result
def modelpath(name):
    if name not in ('fast','s32','s16','s8','pilot'):raise ValueError(name)
    p=M/(name+'.g2')
    if digest(p)!=load(p.with_suffix('.json'))['sha256']:raise ValueError(name)
    return p

def cli():
    parser=argparse.ArgumentParser()
    parser.add_argument('job',choices=('doctor','a1','generate','train','resume','export','evaluate','reference',
        'verify','test','build','parity','game-build','play','toggle','performance','stability','profile','rollback',
        'stock-test','native-perf','controls','capture','game-score','game-train','report','continue'))
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--vk',action='store_true')
    parser.add_argument('--virtual',action='store_true')
    parser.add_argument('--key',choices=['F1','F2','F3'],default='F3')
    parser.add_argument('--level',choices=['easy','fence'],default='easy')
    parser.add_argument('--model',default='fast')
    parser.add_argument('--split',choices=['train','dev','exam'],default='dev')
    parser.add_argument('--data',type=Path,default=WORK/'ray2')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--game',action='store_true')
    parser.add_argument('--size',choices=['320','1080','1440','both'],default='both')
    a=parser.parse_args()
    g.private(WORK).mkdir(exist_ok=True,mode=0o700)
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
    job=a.job
    out=g.private(a.out) if a.out else None
    data=g.private(a.data)
    if job=='doctor':return doctor()
    if job=='verify':return verify()
    if job=='a1':
        import a1_check
        return a1_check.check(BASE,a.vk)
    if job=='build':return build(a.vk)
    if job=='game-build':return installer.prepare(a.offline)
    if job=='play':return installer.session(a.virtual,a.offline,a.key,'map-easy/'+a.level)
    if job=='rollback':return installer.rollback()
    if job=='stock-test':return installer.stock_probe()
    if job=='test':
        build(a.vk)
        e=dict(os.environ,G2_CPU_EXE=str(CPU),G2_CPU=str(CPU))
        if a.vk:e['G2_VULKAN_EXE']=str(VK)
        if (WORK/'study/s32-391/last.pt').exists():e['G2_STUDY']=str(WORK/'study')
        if (WORK/'fastStudy/fast-391/last.pt').exists():e['G2_FAST_STUDY']=str(WORK/'fastStudy')
        sp.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-v'],check=True,env=e)
        return
    if job=='native-perf':
        import hardware
        return hardware.run(out or WORK/('native-'+str(time.time_ns())),a.offline)
    if job=='controls':
        import acceptance
        return str(acceptance.controls().relative_to(BASE))
    if job=='toggle':
        summary=installer.session(True,a.offline,a.key,'map-easy/'+a.level)
        from game.local_evidence import film
        art=film((BASE/summary['proof']).parent/'play')
        summary.update(local_frames=len(art['frames']))
        return summary
    if job in ('performance','stability','capture'):
        installer.prepare(a.offline)
        import trials
        out=out or (WORK/(job+'-'+str(time.time_ns())))
        model=modelpath(a.model);binary=installer.LIVE/'neverball-g2'
        with installer.locked(False):
            installer.audit()
            if job=='capture':
                import game_target,holdout
                if a.split=='exam':holdout.capture(out,binary)
                else:game_target.acquire(out,binary,model,game_target.TRAIN if a.split=='train' else game_target.LEVELS)
            elif job=='performance':
                sizes={'320':[(320,180)],'1080':[(1920,1080)],'1440':[(2560,1440)],'both':[(1920,1080),(2560,1440)]}
                trials.batch(binary,model,out,sizes[a.size])
            else:
                out.mkdir(exist_ok=False,parents=True)
                with g.display(g.env(g.ROOT,out/'server'),out/'xvfb',800,600) as display:
                    trials.run(binary,model,out/'long',4,seconds=1801,private_display=display)
                    installer.diagnose(binary,model,out/'restart',display,level='map-easy/fence')
                trials.confirm(out/'restart',model,installer.LIVE/'g2cpu')
        return str(out.relative_to(BASE))
    if job=='report':
        import report2
        return report2.make(out)
    if job=='continue':
        import resume
        return resume.run(a.offline)
    import torch,spatial,fast,fit2,scene2,evaluate2 as ev,holdout
    torch.set_num_threads(1)
    model=modelpath(a.model)
    if job in ('train','game-train','resume'):
        if job=='resume' and (out is None or not out.is_dir()):parser.error('resume needs --out with an existing study')
        if job=='resume' and (a.game or job=='game-train'):
            import game_fit,game_target
            old=load(out/'manifest.json')
            for k,levels in [('train',game_target.TRAIN),('dev',game_target.LEVELS)]:
                if game_fit.inputs(data/k,levels)[1]!=old[k]:raise ValueError('different game data')
        elif job=='resume':
            previous=load(out/'color.json')
            actual=spatial.sha(b''.join((data/k/'manifest.json').read_bytes() for k in ('train','dev')))
            if previous['data_id']!=actual:raise ValueError('different ray2 data')
        out=out or WORK/('study-'+str(time.time_ns()))
        if job=='game-train' or a.game:
            import game_fit
            game_fit.study(data/'train',data/'dev',out,job=='resume')
        else:
            for split in ('train','dev'):scene2.generate(split,data/split)
            fit2.study(data,out,job=='resume')
        return str(out.relative_to(BASE))
    if job=='export':
        if not a.input:parser.error('provide --input .work/.../last.pt')
        inp=g.private(a.input)
        ck=torch.load(inp,map_location='cpu',weights_only=True)
        name=ck['cfg']['kind']
        module=fast if name=='fast' else spatial
        net=fast.Fast() if name=='fast' else fit2.make(name)
        net.load_state_dict(ck['best_state'])
        dest=out or new('export')/'model.g2'
        if not isinstance(net,(fast.Fast,spatial.Net)):raise ValueError('only G2 models')
        return module.export(net,dest)
    if job=='generate':
        if a.split=='exam':holdout.verify()
        return [p.name for p in scene2.generate(a.split,data/a.split)]
    if job=='evaluate':
        out=out or new('evaluation')
        if a.split=='exam':ev.heldout(data,out)
        else:
            scene2.generate(a.split,data/a.split)
            ev.evaluate(data,a.split,out,gate=ev.load(M/'gate.json'))
        return str(out.relative_to(BASE))
    if job=='game-score':
        dest=out or new('game-score')/'rows.json.gz'
        r=holdout.score(data,dest,holdout.LEVELS if a.split=='exam' else holdout.game_target.LEVELS)
        return dict(valid=r['valid'],output=dest)
    if job=='reference':
        import measure2
        net=(fast if a.model=='fast' else spatial).decode(model.read_bytes())
        return measure2.reference_inventory(a.input,lambda d:spatial.predict(net,d['x']),BASE.parent)
    if job in ('parity','profile'):
        if not CPU.is_file() or (a.vk and not VK.is_file()):build(a.vk)
        if job=='profile':
            if not a.vk:parser.error('profile needs --vk')
            import vk_profile
            return vk_profile.measure(model,VK,WORK/'profile')
        if a.vk:
            import vk_check
            return vk_check.execute(model,CPU,VK,WORK/'parity')
        sp.run([sys.executable,'-m','unittest','discover','-s','tests','-p','test_chain.py'],check=True)
if __name__=='__main__':dump(cli())
