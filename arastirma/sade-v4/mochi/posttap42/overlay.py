"""Strict stock/experiment split for the private posttap42 laboratory. No graph invocation."""
from collections import Counter
from contextlib import contextmanager
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct

if __package__:
    from . import build_tap as b
else:
    import build_tap as b

require,digest = b.require,b.digest
LAB,BASE,OUT = b.LAB,b.BASE,b.OUT
MODULE = b.HERE.parent/"assets.py"
require(digest(MODULE)=="1915f535b7f545f6fd008ac7688d304e8070919be1f5ced9f72f341f931e48fd","asset helper")
spec = importlib.util.spec_from_file_location("_tap_assets",MODULE)
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)
WEIGHTS = {name:key for key,(name,_) in assets.MODELS.items()}
TEMP = Path("shaders-rdna2/temporal")
GRADE = "temporal_post_fp32h16_grade.spv"
PRE = {b.NAMES[0],b.NAMES[2]}
POST = b.NAMES[1]
CONFIG = {"small":"CC_SMALL_FP8","silver":"CC_SILVER_AARDWOLD"}
METHODS = {"chime":"1","aralik":"2","spar":"3"}


def check_job(method,strength):
    require(method in METHODS and METHODS[method]==str(strength),"posttap requires the declared V4 method and strength")


def bindings():
    path = b.HERE/"build.json"
    require(digest(path)==digest(OUT/"build.json"),"different posttap manifest")
    rec = json.loads(path.read_text())
    require(rec["stock"]==b.EXPECTED and set(rec["posttap"])==set(b.NAMES)
            and rec["compiler"]==b.COMPILER and rec["archive"]==b.ARCHIVE
            and rec["rule"]==digest(b.HERE/"recipient.glsl") and rec["builder"]==digest(Path(b.__file__))
            and rec["sources"]==b.inputs(),"source/build mismatch")
    for name in b.NAMES:
        require(digest(OUT/"stock"/name)==b.EXPECTED[name] and
                digest(OUT/"posttap"/name)==rec["posttap"][name]!=b.EXPECTED[name],
                "wrong temporal module "+name)
    return rec["posttap"]


def destination(root):
    root = Path(root)
    require(root.resolve()==root and root.is_relative_to(OUT) and root!=OUT
            and root.relative_to(OUT).parts[0] not in ("stock","posttap","bin"),"private absolute destination")
    return root


def inventory(root):
    require(root.is_dir() and not root.is_symlink(),"invalid model root")
    files,dirs = {},set()
    for p in root.rglob("*"):
        require(not p.is_symlink(),"link in model root")
        key = p.relative_to(root).as_posix()
        if p.is_dir():
            dirs.add(key)
            continue
        require(p.is_file() and p.stat().st_nlink==1,"invalid asset")
        if key=="dlssnr-amd/pipeline-rdna2.cache":
            require(p.stat().st_size==32 and digest(p)==assets.LLVMP_CACHE_HEADER,"unexpected pipeline cache")
            continue
        files[key]=digest(p)
    return files,dirs


def check_sets(original,patched,allow):
    files,dirs = original
    other,folders = patched
    require(dirs==folders and files.keys()==other.keys(),"added or missing asset")
    diff = {k:other[k] for k,v in files.items() if other[k]!=v}
    require(diff==allow,"unverified model/shader changes")
    return diff


def verify(root,model):
    root = destination(root)
    require(model in CONFIG,"unknown model")
    stock = LAB/"assets"/model
    assets.check_tree(stock,model,runtime=True)
    permitted = {(BASE/name).as_posix():value for name,value in bindings().items()}
    before = inventory(stock)
    require(all(before[0][(BASE/name).as_posix()]==v for name,v in b.EXPECTED.items()),"stock temporal mismatch")
    changes = check_sets(before,inventory(root),permitted)
    name,weight = assets.MODELS[model]
    return dict(model=model,network=CONFIG[model],weight_name=name,weight_sha256=weight,
                stock_common=assets.COMMON,build_sha256=digest(b.HERE/"build.json"),
                overlay_sha256=digest(Path(__file__)),changes=changes)


def prepare(root,model):
    root = destination(root)
    require(model in CONFIG,"unknown model")
    stock = LAB/"assets"/model
    assets.check_tree(stock,model,runtime=True)
    mods = bindings()
    require(not root.exists(),"no overwrite")
    def copy(source,target):
        relative = Path(source).relative_to(stock)
        if relative.parent==BASE and relative.name in mods:
            source = OUT/"posttap"/relative.name
        return shutil.copyfile(source,target)
    shutil.copytree(stock,root,copy_function=copy,ignore=shutil.ignore_patterns("pipeline-rdna2.cache"))
    return verify(root,model)


@contextmanager
def watch(root):
    """Watch just the isolated, otherwise idle root while its only child runs."""
    root = destination(root)
    require((root/BASE).resolve(strict=True)==root/BASE,"expected private temporal directory")
    libc = ctypes.CDLL(None,use_errno=True)
    fd = libc.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
    if fd<0:
        raise OSError(ctypes.get_errno(),"inotify_init1")
    events = []
    try:
        ids = {}
        for location,key in ((root/BASE,"temporal"),(root/assets.BASE,"asset")):
            wd = libc.inotify_add_watch(fd,os.fsencode(location),0x20|0x08|0x0fc0) # open, close-write, changes
            if wd<0:
                raise OSError(ctypes.get_errno(),"inotify_add_watch")
            ids[wd]=key
        yield events
        while True:
            try:
                data = os.read(fd,65536)
            except BlockingIOError:
                break
            if not data:
                break
            at=0
            while at<len(data):
                ident,flags,_,n = struct.unpack_from("=iIII",data,at)
                at+=16
                name = os.fsdecode(data[at:at+n].split(b"\0",1)[0])
                at+=n
                require(ident in ids and not flags&0xC000,"watch lost or events dropped")
                interesting = name in WEIGHTS or (ids[ident]=="temporal" and name.endswith(".spv"))
                if interesting:
                    require(flags==0x20,"watched source written or changed")
                    events.append(name)
    finally:
        os.close(fd)


def selection(seen,env,model=None):
    """Evidence of file selection, not a count of GPU dispatches or rule hits."""
    require(not any(k in env for k in ("NR_HPASS","NR_HIST16","NR_EXP_NOHI")),
            "temporal or graph variant override")
    names = set(seen)
    weights = names & set(WEIGHTS)
    require(len(weights)==1,"missing or ambiguous model pack")
    actual = WEIGHTS[next(iter(weights))]
    require(model is None or actual==model,"wrong network")
    pre = names & PRE
    require(len(pre)==1 and POST in names,"missing or ambiguous pre/post path")
    other = names-weights-pre-{POST,GRADE,"motion_luma.spv","motion_estimate.spv"}
    require(not other,"unexpected files "+str(sorted(other)))
    name = next(iter(pre))
    mods = bindings()
    return dict(model=actual,pre=name,post=POST,pre_sha256=mods[name],post_sha256=mods[POST],
                grade_file_opened=GRADE in names,opens=dict(Counter(seen)))
