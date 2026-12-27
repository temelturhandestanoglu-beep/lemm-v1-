"""Build the private full-path experiment. Never invoke the runtime."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

HERE=Path(__file__).resolve().parent
MOCHI=HERE.parent
ROOT=Path("/workspace/scratch/mochi40/depthsplit42b")
OUT=ROOT/"build"
BASE=Path("/workspace/scratch/mochi40/large/build")
SOURCE={
    "depth42/build_depth.py":"e1a9826d281b8d1737d58515cfa772e8e069e816aea534a99ba38b2455270f87",
    "depth42/depth.py":"0eda9e47e3808ed56d40ae15fed5baf4ae32d2192dc10023443b4316eb3c68c4",
    "depth42/build.json":"5d89f45e245c48a1d04fa4635f8dd37b2fe99993934a479817f72e0f92cab683",
    "stripe.py":"14cfa59855f4c1e791d1797bf5828ae3977c9ba4f74e6cf98bfffd41285f8662",
}
SPAR=Path("/workspace/scratch/spar36/spar/v.comp")
PIN="9c496366f1591ba1f6b13e0fbe47ac8db9ddce1ad6e28adb71a8b6c5af64a803"


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    check(path.is_file() and not path.is_symlink(),"unexpected file "+str(path))
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def verify_sources():
    for key,pin in SOURCE.items():
        check(sha(MOCHI/key)==pin,"changed "+key)


verify_sources()
sys.path.insert(0,str(MOCHI))
try:
    bd=importlib.import_module("depth42.build_depth")
    check(Path(bd.__file__)==MOCHI/"depth42/build_depth.py","builder")
finally:
    sys.path.pop(0)


def generate():
    verify_sources()
    previous=bd.checked()
    check(sha(SPAR)==PIN and ROOT.resolve()==ROOT,"source or redirected output")
    source=(bd.OUT/"depth.cpp").read_text()
    check(previous["products"]["depth.cpp"]=="9089f9a8b30a0de35e1ed5eabe023a6ca2fc00798e09923bc71b8d1bf52a2fde","host")
    def edit(key,text):
        nonlocal source
        check(source.count(key)==1,"host anchor "+key)
        source=source.replace(key,text)
    edit("#include <vulkan/vulkan.h>",'#include <vulkan/vulkan.h>\n#include "route.hpp"')
    edit("    const auto& strength=job.strength;",r"""    const auto& strength=job.strength;
    require(strength=="3" && job.map=="normal" && job.policy=="full","Only normal full 3");
    require(job.output.size()>=8 && job.output.ends_with(".rgba"),"Split output name");
    const auto route=job.output.substr(job.output.size()-8,3);""")
    edit("            const auto result=rt.record_engine(gpu.cmd,e,controls);",r"""            require(!nm.use && bool(nm.history.image)==(t>0),"Wrong history path");
            route42::trace.inNetwork=true;
            const auto result=rt.record_engine(gpu.cmd,e,controls);
            route42::trace.inNetwork=false;""")
    edit("        const auto ran=stage.record(gpu.cmd,f,net);",r"""        route42::trace.start(t,route);
        const auto ran=stage.record(gpu.cmd,f,net);
        route42::trace.finish();""")
    return source


def identity():
    check(OUT.resolve(strict=True)==OUT and os.access(OUT/"split",os.X_OK),"executable")
    check((OUT/"split.cpp").read_text()==generate(),"host derivation")
    check(sha(HERE/"route.hpp")==sha(OUT/"route.hpp"),"mask header")
    return dict(sources=SOURCE,spar=PIN,builder=sha(Path(__file__)),
                objects=bd.checked()["base"],link="-Wl,--wrap=vkCmdPushConstants",
                products={key:sha(OUT/key) for key in ("split","route.hpp","split.cpp","split.o")})


def checked():
    row=identity()
    check(sha(OUT/"build.json")==sha(HERE/"build.json") and
          row==json.loads((HERE/"build.json").read_text()),"unknown split build")
    return row


def build():
    source=generate()
    bb=bd.inputs()
    OUT.mkdir(parents=True)
    (OUT/"split.cpp").write_text(source)
    (OUT/"route.hpp").write_bytes((HERE/"route.hpp").read_bytes())
    args=[a.replace(str(bb.b.CORE),str(BASE/"core")) for a in bb.b.compile_args(BASE)[:-len(bb.b.SOURCES)]]
    objects=[BASE/k for k in bb.PINS if k.endswith(".o")]
    for cmd in ([*args,"-c","split.cpp","-o","split.o"],
                [args[0],"split.o",*objects,"-pthread","-ldl","-Wl,--wrap=vkCmdPushConstants",
                 "-l:libvulkan.so.1","-o","split"]):
        subprocess.run(cmd,cwd=OUT,env=dict(os.environ,TMPDIR=str(OUT)),check=True)
    text=json.dumps(identity(),sort_keys=True,indent=2)+"\n"
    (OUT/"build.json").write_text(text)
    if not (HERE/"build.json").exists():
        with (HERE/"build.json").open("x") as f:
            f.write(text)
    print(checked()["products"],"max KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    build()
