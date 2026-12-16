"""Private lab bridge to Epic's source-built Windows ASDTool, UE 5.8+.

Trusted inputs are independent of the scanned files. The producer attests to
the profile, its complete loose SM6 inventory, and the local engine toolchain
(including adjacent dependencies). The caller confirms identity separately
against the selected game build. Never derive both from one installation.

The returned bytes are an unverified candidate. Even exit code zero cannot
prove a complete database. Check SDK identity, expected state coverage,
failed PSO counts and driver compatibility independently. No registration,
game launch, automatic discovery, guessing root signatures or PSDB creation.

Reference: Epic, Generating a State Object Database for Advanced Shader Delivery.
"""
from dataclasses import dataclass, field
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
from struct import error as StructError
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import ue_index
import ue_inputs as ue


@dataclass(frozen=True)
class Identity:
    build: bytes  # SHA-256 of the trusted release identity
    app: str
    exe: str
    engine: str
    platform: str


@dataclass(frozen=True)
class Pin:
    path: Path
    digest: bytes


@dataclass(frozen=True)
class Profile:
    identity: Identity
    executable: Pin
    tool: Pin
    archives: tuple[Pin,...]
    caches: tuple[Pin,...] = ()


@dataclass(frozen=True)
class Candidate:
    identity: Identity
    data: bytes = field(repr=False)
    bundles: int
    all_compute: bool
    verified: bool = field(init=False,default=False)


def _need(ok):
    if not ok:
        raise ValueError('unsupported or unverified ASDTool input')


def _digest(key):
    return type(key) is bytes and len(key)==32 and any(key)


def _check(path,folder=False):
    _need(isinstance(path,Path) and path.is_absolute() and '..' not in path.parts and
          not str(path).startswith(('//','\\\\')) and
          (os.name!='nt' or re.fullmatch('[A-Za-z]:',path.drive)))
    for parent in (*reversed(path.parents),path):
        s=parent.lstat()
        _need(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400)
        if parent!=path or folder:
            _need(stat.S_ISDIR(s.st_mode))
    if not folder:
        _need(stat.S_ISREG(s.st_mode) and s.st_nlink==1)
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns


def _verify(pin,destination=None):
    _need(type(pin) is Pin and _digest(pin.digest))
    before=_check(pin.path)
    _need(0<before[2]<=512<<20)
    digest=sha256()
    with pin.path.open('rb') as source:
        remaining=before[2]
        while remaining:
            chunk=source.read(min(remaining,1<<20))
            _need(chunk)
            remaining-=len(chunk)
            digest.update(chunk)
            if destination is not None:
                destination.write(chunk)
        _need(not source.read(1))
    _need(before==_check(pin.path) and digest.digest()==pin.digest)
    return before


def _stage(items,folder,suffix):
    folder.mkdir()
    names={}
    for pin in items:
        _need(type(pin) is Pin and isinstance(pin.path,Path))
        name=pin.path.name
        # A profile attests to the real shader format. Filename checks only
        # reject contradictions and constrain the names copied into scratch.
        _need(re.fullmatch(r'[a-zA-Z0-9_+.-]{1,200}',name) and
              re.search(r'(?:^|[-_.])PCD3D_SM6(?:[-_.]|$)',name.upper()) and
              not re.search(r'(?:^|[-_.])(?:PCD3D_)?SM5(?:[-_.]|$)',name.upper()) and
              name.casefold().endswith(suffix))
        folded=name.casefold()
        if folded in names:
            _need(names[folded]==pin.digest)
            _verify(pin)
            continue
        with (folder/name).open('xb') as output:
            _verify(pin,output)
        names[folded]=pin.digest
    return len(names)


def _audit(shader,cache,all_compute):
    """Reject inconsistent staged v2 tables and v28/29 cache references.

    This is a necessary check only. Archive payloads can be wrapped or
    compressed. Only the trusted external release identifies SM6 bytecode.
    """
    stages={}
    definitions={}
    budget=ue.Budget()
    for path in shader.iterdir():
        with path.open('rb') as f:
            layout={}
            catalog=ue._library(ue.Reader(f,path.stat().st_size,budget),{},details=layout)
            entries=ue.FORMATS[3].iter_unpack(layout['code'])
            for key,(at,size,raw,stage) in zip(catalog,entries,strict=True):
                _need(stages.setdefault(key,stage)==stage and size<=ue.MAX_RAW)
                f.seek(layout['start']+at)
                blob=f.read(size)
                definition=raw,sha256(blob).digest()
                _need(len(blob)==size and definitions.setdefault(key,definition)==definition)
    if all_compute:
        _need(5 in stages.values())
    if not cache.exists():
        return list(stages.values()).count(5)
    family=None
    for path in cache.iterdir():
        _need(path.stat().st_size<=ue_index.MAX_BYTES)
        data=path.read_bytes()
        identity=ue_index._HEADER.unpack_from(data)[1:4]
        version,_,platform=identity
        _need(version in (28,29) and platform==49 and family in (None,identity))
        family=identity
        rows=[]
        ue_index._parse(data,audit=rows)
        # Walk metadata in the same order as the checked opaque body audit.
        toc=ue_index._HEADER.unpack_from(data)[5]
        _,shared=ue_index._PREFIX.unpack_from(data,toc)
        pos=toc+ue_index._PREFIX.size+shared*ue_index._GUID.size+ue_index._ORDER.size
        for _,_,ids in rows:
            _,at,*_,refs=ue_index._META.unpack_from(data,pos)
            pos+=ue_index._META.size+20*refs+ue_index._POST.size
            kind=ue_index._TYPE.unpack_from(data,at)[0]
            _need(ids<=stages.keys())
            kinds={stages[k] for k in ids}
            if kind==0:
                _need(kinds=={5} and len(ids)==1)
            else:
                _need(kind==1 and kinds<={0,1,2,3,4} and (0 in kinds or 1 in kinds))
    return list(stages.values()).count(5)


def generate(profile,observed,scratch,*,all_compute=True,one_thread=True,run=None):
    """Use only an idle, trusted local installation and separate lab scratch.

    Pass all pinned .rec and .stable files in profile.caches to merge them.
    An empty tuple selects archive-only compute. Optional run is an injected
    process boundary for tests. Unknown or incomplete input yields no result.
    """
    try:
        _need(type(profile) is Profile and type(observed) is Identity and
              type(profile.identity) is Identity and profile.identity==observed and
              _digest(profile.identity.build))
        _need(_digest(observed.build) and observed.platform=='PCD3D_SM6' and
              re.fullmatch(r'5\.(?:[89]|[1-9][0-9])',observed.engine) and
              re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}',observed.app) and
              re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,150}\.exe',observed.exe,re.I))
        _need(type(profile.archives) is tuple and type(profile.caches) is tuple and
              profile.archives and len(profile.archives)+len(profile.caches)<=32 and
              type(all_compute) is bool and type(one_thread) is bool and
              (profile.caches or all_compute))
        pins=(profile.executable,profile.tool)+profile.archives+profile.caches
        _need(all(type(p) is Pin and isinstance(p.path,Path) and _digest(p.digest) for p in pins))
        tool=profile.tool.path
        _need(profile.executable.path.name==observed.exe and
              tuple(p.casefold() for p in tool.parts[-4:])==
              ('engine','binaries','win64','asdtool.exe') and profile.tool.digest!=profile.executable.digest)
        _check(scratch,folder=True)
        _need(all(not scratch.is_relative_to(p.path.parent) for p in pins))
        if run is None:
            _need(os.name=='nt')
            run=subprocess.run
        stamps=[_check(pin.path) for pin in pins]
        _need(sum(s[2] for s in stamps)<=2<<30)
        _verify(profile.executable)
        with TemporaryDirectory(dir=scratch) as tmp:
            cwd=Path(tmp)
            shader,cache,out=cwd/'code',cwd/'bundles',cwd/'out'
            out.mkdir()
            _stage(profile.archives,shader,'.ushaderbytecode')
            argv=[str(tool),'generatesodb','-ShaderCodeDir='+str(shader),'-OutputDir='+str(out),
                  '-Name='+observed.app,'-ExeFilename='+observed.exe,'-Engine=UnrealEngine'+observed.engine]
            if all_compute:
                argv.append('-AllCompute')
            bundles=0
            if profile.caches:
                bundles=_stage(profile.caches,cache,('.rec.upipelinecache','.stable.upipelinecache'))
                argv.append('-BundleDir='+str(cache))
            if one_thread:
                argv.append('-OneThread')
            _audit(shader,cache,all_compute)
            _verify(profile.tool)
            _need(stamps==[_check(p.path) for p in pins])
            result=run(argv,cwd=cwd,shell=False,check=False,timeout=600,stdin=subprocess.DEVNULL)
            _need(result.returncode==0 and stamps==[_check(p.path) for p in pins])
            output=out/'default.sodb'
            _check(out,folder=True)
            _need(list(out.iterdir())==[output])
            before=_check(output)
            _need(0<before[2]<=128<<20)
            with output.open('rb') as f:
                data=f.read(before[2]+1)
            _need(len(data)==before[2] and before==_check(output) and list(out.iterdir())==[output])
            return Candidate(observed,data,bundles,all_compute)
    except (ValueError,TypeError,OSError,StructError,subprocess.SubprocessError):
        return None


def audit_controls(root):
    """Read-only cross-build controls. No application identity is asserted."""
    import cache_audit
    import cooked_lab
    with TemporaryDirectory() as tmp:
        shader,cache=Path(tmp)/'code',Path(tmp)/'bundles'
        shader.mkdir()
        for name in ('plunder','genome'):
            archive=cooked_lab.verified(root,cooked_lab.SAMPLES,name+'/archive.bin')
            (shader/'sample').write_bytes(archive)
            count=_audit(shader,cache,True)
            cache.mkdir()
            rejected=0
            for k in ('com','rogue','weird'):
                with (root/(k+'.bin')).open('rb') as f:
                    data=cache_audit.verified(k,f.read(cache_audit.PINS[k][0]+1))
                (cache/'foreign').write_bytes(data)
                try:
                    _audit(shader,cache,True)
                except ValueError:
                    rejected+=1
            _need(rejected==3)
            (cache/'foreign').unlink()
            cache.rmdir()
            print(f'EPIC_AUDIT {name} compute_ids={count} rejected={rejected} '
                  'app_verified=0 tool_calls=0 generated=0')


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='--audit':
        raise SystemExit('Usage: epic_source.py --audit PINNED_SAMPLE_DIR')
    audit_controls(Path(sys.argv[2]))
