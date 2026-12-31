"""Isolate a fresh capture of both extra sequences with one live and one offline model."""
from pathlib import Path
import argparse,gzip,shutil,tempfile
from identity import encode,sha
from client import exclusive
from . import acquire as a,annotate,paired,extended,checkpoint


def run(live,aux,out):
    a.WORK.mkdir(parents=True,exist_ok=True)
    if out.exists() or out.is_symlink() or out.parent.resolve()!=a.WORK.resolve():
        raise ValueError('new private archive required')
    if shutil.disk_usage(a.WORK).free<100*1024**2:raise OSError('low space')
    if sha(live)!='e7f694da96ac23a230699f875fb716ba4e001dda86ac7e4b09e98695aba5605e':
        raise ValueError('expected P07m')
    if sha(aux)!='ed351900de66885d2864f400da51ee62e57382ff5d82ab0df70159b76253699b':
        raise ValueError('expected P06')
    paired.torch.set_num_threads(1)
    with tempfile.TemporaryDirectory(dir=a.WORK) as d:
        home=Path(d)
        b=annotate.build(home,live.resolve(),'p07m')
        predict=paired.references(home,b)
        result=dict(meta=b.meta,rows=[],controls={},acceptance=False,development=True)
        for level in a.TRACK:
            observer=extended.Inspector(None)
            with tempfile.TemporaryDirectory(dir=home) as tmp:
                folder=Path(tmp)
                with exclusive(timeout=480):
                    with a.base.g.display(a.base.g.env(a.base.SDK,folder/'server'),folder/'display',800,600) as display:
                        b.launch(home,folder,display,level,True)
                for row in annotate.capture(folder,b,level,True):
                    images=a.images(folder,row)
                    observer.masks=annotate.regions(folder,row,images['X'])
                    result['rows'].append(paired.measure(row,images,predict,observer))
                control=checkpoint.auxiliary(folder,aux)
                checkpoint.check(control,result)
                result['controls'][level]=control
        with out.open('xb') as f:f.write(gzip.compress(encode(result),mtime=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ['live','aux','out']:parser.add_argument(key,type=Path)
    args=parser.parse_args()
    run(args.live,args.aux,args.out)
