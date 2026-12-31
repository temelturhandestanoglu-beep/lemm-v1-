"""Explicit Linux research commands. No display is opened by installation or verification."""
from pathlib import Path
import argparse,json,tempfile
from . import runner as e

def select(label):
    if not label.isascii() or not label.startswith('p') or not all(c.isalnum()or c=='-' for c in label):
        raise ValueError('candidate label')
    model=e.ROOT/'s32/next/pixel/models'/(label+'.lnr')
    src=e.local_sources(model,label)
    spec=e.spec_for(model,label,src)
    return model,e.WORK/e.name_for(spec),spec

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['install','verify','play','diagnose','rollback'])
    p.add_argument('label')
    p.add_argument('--level',choices=['easy','fence','maze'],default='easy')
    p.add_argument('--height',type=int,choices=[180,720,1080,1440],default=1440)
    args=p.parse_args()
    model,home,spec=select(args.label)
    if args.action=='install':home=e.install(model,args.label)
    if args.action=='rollback':
        print('Removed',e.rollback(home));return
    if args.action=='diagnose':
        from .diagnose import run
        result=run(home,args.level)
        print(e.encode(result).decode())
        if not result['passed']:raise SystemExit(2)
        return
    with e.lock(True):
        rec=e.verify(home)
        if spec!=rec['spec']:raise ValueError('source identity')
        print(e.encode(rec).decode(),flush=True)
        if args.action=='play':
            import trials
            with tempfile.TemporaryDirectory(dir=e.WORK)as tmp:
                folder=Path(tmp)/'private'
                trials.run(home/'neverball',home/'weights.lnr',folder,0,(args.height*16//9,args.height),
                           level='map-easy/'+args.level,sdk=e.SDK)
                log=(folder/'run.log').read_text(errors='replace')
                if ('LNR loaded '+spec['sha256']+' '+args.label+' ' not in log or
                    'LNR evaluated '+spec['sha256']+' ' not in log or 'G2 error:' in log):
                    raise ValueError('model error or no active gameplay')
                if e.verify(home)!=rec:raise ValueError('installation changed')
if __name__=='__main__':main()
