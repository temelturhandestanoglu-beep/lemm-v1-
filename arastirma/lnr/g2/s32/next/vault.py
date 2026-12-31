"""Read-only review of an immutable research tree or a clean arastirma/lnr archive."""
from pathlib import Path
import stat,subprocess,hashlib,json,gzip
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
TREE=ROOT.parent
WORK=ROOT/'.work/lumen'
BASE='b1438da3688ab3612e4fbce3f1dc14b87fc1edee'
A1='2b92ae57395e234bce435fd1881e79f4f3779360'
G2='f22f7fc394428e389619bf3a7afce9844f100c01'
PREFIX='arastirma/lnr/g2/s32/next/'

def require(condition,why):
    if not condition:raise ValueError(why)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(name):
    p=HERE/name
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())

def normal(p):
    s=p.lstat().st_mode
    require(stat.S_ISREG(s) and not s&0o111 and p.resolve()==p,'type/path/mode '+p.name)
    return sha(p)

def inventory():
    files={}
    for p in sorted(HERE.rglob('*')):
        require(not p.is_symlink(),'symlink')
        if p.is_dir() or p==HERE/'checksums.json':continue
        files[p.relative_to(HERE).as_posix()]=normal(p)
    return files

def git(*args):
    return subprocess.check_output(['git','-C',str(TREE.parents[1]),*args],text=True).splitlines()

def check_git():
    require(git('branch','--show-current')==['arastirma/lnr'],'unexpected branch')
    for rev,prefix in [(A1,'arastirma/lnr/g2/'),(G2,'arastirma/lnr/g2/s32/'),(BASE,PREFIX)]:
        for row in git('diff','--no-renames','--raw',rev,'HEAD'):
            meta,name=row.split('\t')
            require(meta.split()[1]=='100644' and meta.split()[-1]=='A' and name.startswith(prefix),
                    'scope '+name)
    expected={PREFIX+p for p in [*inventory(),'checksums.json']}
    require(set(git('ls-files','--',PREFIX))==expected,'index scope')
    for rev in ('HEAD','--cached'):
        require(not git('diff','--no-renames','--raw',rev),'non-clean worktree/index')
    return git('rev-parse','HEAD')[0]

def verify():
    normal(HERE/'checksums.json')
    manifest=read('checksums.json')
    actual=inventory()
    require(manifest==actual,'manifest mismatch '+str(sorted(k for k in manifest.keys()|actual.keys()
                if manifest.get(k)!=actual.get(k))[:8]))
    before=read('protected.json')
    require(before['base']==BASE and len(before['paths'])==665,'protected inventory')
    for name,d in before['paths'].items():
        require(normal(TREE/name)==d,'protected '+name)
    lock=read('lock.json')
    require(lock['files']=={k:v for k,v in actual.items() if frozen(k)},'candidate lock')
    cand=read('candidate.json')
    require(cand['sha256']==sha(HERE/cand['path'])==lock['model'],'model lock')
    for row in cand['evidence'].values():
        require(all(actual[k]==v for k,v in row['files'].items()),'mismatched diagnostic evidence')
    require(all(normal(ROOT/k)==v for k,v in lock['previous'].items()),'legacy rule changed')
    head=check_git() if (TREE.parents[1]/'.git').exists() else None
    return dict(verified=True,protected=len(before['paths']),new=len(actual)+1,
                head=head,archive=head is None,model=cand['sha256'],lock=actual['lock.json'])

def frozen(name):
    return name.endswith(('.py','.cpp','.lnr','.npz','.g2','.zip','ON-KAYIT.md','plan.md')) or name in (
        'candidate.json','protected.json','controls/models/training.json')
