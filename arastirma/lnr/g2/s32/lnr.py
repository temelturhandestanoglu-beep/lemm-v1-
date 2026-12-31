"""One entry point in the new research tree. No fallback to the earlier launcher."""
import argparse,json,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
os.chdir(ROOT)
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
sys.path[:0]=[str(HERE),str(ROOT)]
from identity import WORK,EV,read,candidate

def cli():
    parser=argparse.ArgumentParser()
    parser.add_argument('action')
    parser.add_argument('--model',default='g32')
    parser.add_argument('--level',choices=['easy','fence'],default='easy')
    parser.add_argument('--virtual',action='store_true')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--input',type=Path,action='append')
    parser.add_argument('--width',type=int,default=320,choices=[320,1920,2560])
    parser.add_argument('--seed',type=int,default=391)
    parser.add_argument('--split',choices=['train','dev','exam'],default='dev')
    parser.add_argument('--vk',action='store_true')
    a=parser.parse_args()
    import package32 as p
    p.prepare_dir()
    name=a.model
    record,model=candidate(name)
    if a.action=='reference':
        import silver32
        return silver32.batch(a.input or [],model,split=a.split)
    from identity import atomic
    if a.action=='doctor':
        import g2
        d=g2.doctor()
        d.pop('models')
        d.pop('portable')
        return dict(environment=d,candidate=record,installed=p.location(name).exists())
    if a.action=='install':return p.install(name,a.offline)
    if a.action=='rollback':return p.rollback(name)
    if a.action=='audit':return p.audit(name)
    if a.action in ('play','toggle'):return p.play(name,a.virtual or a.action=='toggle',a.level)
    if a.action in ('controls','stock'):
        import controls32
        return controls32.negative(name) if a.action=='controls' else controls32.stock(name)
    if a.action in ('view','view-check'):
        import viewer32
        return viewer32.open_view(name,a.input or [],check=a.action=='view-check')
    if a.action in ('performance','native-perf','stability'):
        import bench32
        if a.virtual:
            if a.action!='performance':parser.error('only diagnostic performance may use a virtual screen')
            return bench32.quick([name])
        return bench32.native(name,a.action=='stability')
    if a.action in ('capture','game-score'):
        import game32
        if a.action=='capture':
            home=game32.capture(name,a.level,a.width)
            return dict(path=str(home.relative_to(ROOT)),model=record['sha256'])
        if len(a.input or [])!=1:parser.error('supply the local capture folder')
        return game32.score(name,a.input[0])
    if a.action=='parity':
        import parity32,g2
        if not parity32.CPU.exists() or (a.vk and not parity32.VK.exists()):g2.build(a.vk)
        return parity32.run(name,a.vk)
    if a.action=='test':
        import unittest
        suite=unittest.defaultTestLoader.discover(str(HERE/'tests'))
        report=unittest.TextTestRunner(verbosity=1).run(suite)
        if not report.wasSuccessful():raise SystemExit(1)
        return dict(count=report.testsRun,skipped=len(report.skipped))
    if a.action in ('train','checkpoint-test','score','continue','data'):
        import recovery32 as r
        if a.action=='continue':
            import gate32
            return gate32.resume(name)
        with p.lock(True,'research'):
            data=r.data_home()
            if a.action=='train':return r.train(name,a.seed,data)
            if a.action=='checkpoint-test':return r.interrupt(data)
            if a.action=='data':
                r.prepare(data)
                return str(data.relative_to(ROOT))
            import score32
            if a.split=='exam':
                import gate32,light32
                gate32.check(name)
                source=WORK/'blind/exam'
                light32.generate('exam',source)
            else:
                r.prepare(data)
                source=data/a.split
            scores=score32.evaluate(a.split,source,WORK/('results-'+a.split))
            return score32.report(scores,name)
    if a.action in ('verify','report'):
        import accept32
        return accept32.verify(name,a.action=='verify')
    parser.error('unknown action')

if __name__=='__main__':
    print(json.dumps(cli(),ensure_ascii=False,indent=2,allow_nan=False,default=str))
