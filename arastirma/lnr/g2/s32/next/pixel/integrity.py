"""Read-only legacy Git delta and archive manifest verification."""
from pathlib import Path
import subprocess,stat,json,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
TREE=ROOT.parent
TOP=TREE.parents[1]
BASE='ef297f92ae96883231b9e2f70f3d5f742cdb930a'
PREFIX='arastirma/lnr/g2/s32/next/pixel/'
def must(ok,reason):
    if not ok:raise ValueError(reason)

def read(name):return json.loads((HERE/name).read_bytes())

def sha(path):
    m=path.lstat().st_mode
    must(stat.S_ISREG(m) and not m&0o111 and path.resolve()==path,'mode '+path.name)
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory():
    files={}
    for path in sorted(HERE.rglob('*')):
        must(not path.is_symlink(),'link')
        if path.is_dir() or path==HERE/'checksums.json':continue
        files[path.relative_to(HERE).as_posix()]=sha(path)
    return files

def git(*args):return subprocess.check_output(['git','-C',str(TOP),*args],text=True).splitlines()

def verify():
    old=read('protected.json')
    must(old['base']==BASE and len(old['paths'])==1218 and old['mode']=='100644','legacy identity')
    for name,expected in old['paths'].items():
        must(sha(TREE/name)==expected,'legacy '+name)
    current=inventory()
    sha(HERE/'checksums.json')
    must(current==read('checksums.json'),'manifest mismatch')
    head=None
    if (TOP/'.git').exists():
        must(git('branch','--show-current')==['arastirma/lnr'],'branch')
        must(git('rev-parse',BASE+'^{tree}')==[old['tree']],'baseline')
        git('merge-base','--is-ancestor',BASE,'HEAD')
        delta={}
        for line in git('diff','--raw','--no-renames',BASE,'HEAD'):
            meta,path=line.split('\t')
            must(meta.split()[1]=='100644' and meta.split()[4]=='A' and path.startswith(PREFIX),'scope')
            delta[path[len(PREFIX):]]=True
        must(set(delta)==set(current)|{'checksums.json'},'identity delta')
        must(not git('status','--porcelain'),'working tree')
        head=git('rev-parse','HEAD')[0]
    return dict(verified=True,archive=head is None,head=head,inventory=len(current)+1,protected=len(old['paths']))
