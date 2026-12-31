"""One entry point in the new research tree. No fallback to the earlier launcher."""
import argparse,json,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
os.chdir(ROOT)
sys.path[:0]=[str(HERE),str(ROOT)]
from identity import WORK,EV,read,candidate

def cli():
    parser=argparse.ArgumentParser()
    parser.add_argument('action')
    parser.add_argument('--model',default='s32')
    parser.add_argument('--level',choices=['easy','fence'],default='easy')
    parser.add_argument('--virtual',action='store_true')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--input',type=Path,action='append')
    parser.add_argument('--width',type=int,default=320,choices=[320,1920,2560])
    parser.add_argument('--seed',type=int,default=391)
    parser.add_argument('--split',choices=['train','dev','exam'],default='dev')
    a=parser.parse_args()
    name=a.model
    record,model=candidate(name)
    if a.action=='reference':
        import silver32
        return silver32.batch(a.input or [],model)
    import package32 as p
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
    parser.error('unknown action')

if __name__=='__main__':
    print(json.dumps(cli(),ensure_ascii=False,indent=2,allow_nan=False,default=str))
