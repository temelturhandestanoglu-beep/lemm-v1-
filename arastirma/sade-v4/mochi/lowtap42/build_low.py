"""Experimental shader builds only. No asset installation, runner or GPU."""
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
from hashlib import sha256

HERE=Path(__file__).resolve().parent
TAP=HERE.parent/"posttap42"
PIN="b7c4165e8af604692e65395b2676582792ea54bdac35ab3fd46c7a5efa76f2cc"
STOCK="c930e20c3efcb8684c4d8c1435efa638a9aab16bdf55d7e73f1c722fc478ad5c"
OUT=Path("/workspace/scratch/mochi40/lowtap42")


def require(condition,why):
    if not condition:
        raise ValueError(why)


def reference():
    path=TAP/"build_tap.py"
    require(sha256(path.read_bytes()).hexdigest()==PIN,"builder pin")
    spec=importlib.util.spec_from_file_location("_lowtap_reference",path)
    b=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    require(b.digest(TAP/"build.json")==STOCK,"stock shader recipe")
    rec=json.loads((TAP/"build.json").read_text())
    require(rec["sources"]==b.inputs() and rec["stock"]==b.EXPECTED and
            b.digest(b.GL)==rec["compiler"] and b.digest(Path(shutil.which("spirv-val")))==rec["validator"],
            "stock GLSL or toolchain")
    return b


def source(b,filename):
    path=b.SH/filename
    code=path.read_text()
    if filename=="fswin_t.comp":
        marker="#extension GL_KHR_shader_subgroup_shuffle : require"
        require(code.count(marker)==1,"subgroup header")
        return code.replace(marker,marker+"\n#extension GL_KHR_shader_subgroup_basic : require\n"
                                          "#extension GL_EXT_control_flow_attributes : require\n"
                                          "#extension GL_KHR_shader_subgroup_ballot : require")
    if path.name=="temporal_history.glsl":
        return code+"\n"+(HERE/"lowtap.glsl").read_text()+"\n"
    require(path.name in ("image_input.glsl","fswin_imgout.glsl"),"non-temporal edit")
    patched=b.patched(path.name,code)
    require(patched.count("pt42recipient(")==1,"expected one receiver")
    return patched.replace("pt42recipient(","lt42recipient(")


def build():
    b=reference()
    require(OUT.resolve()==OUT,"private destination required")
    ceiling=resource.getrlimit(resource.RLIMIT_AS)[1]
    cap=400_000_000 if ceiling==resource.RLIM_INFINITY else min(ceiling,400_000_000)
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
    os.environ["TMPDIR"]=str(OUT)
    dest=OUT/"build"
    dest.mkdir(parents=True)
    src=dest/"src"
    shutil.copytree(b.SH,src)
    for license_file in ("LICENSE","LICENSE-rdna3"):
        shutil.copyfile(b.ROOT/license_file,OUT/license_file)
    files=("fswin_t.comp","include/image_input.glsl","include/fswin_imgout.glsl","include/temporal_history.glsl")
    edited={}
    for file in files:
        p=src/file
        p.write_text(source(b,file))
        edited[file]=b.digest(p)
    products={}
    for name in b.NAMES:
        products[name]=b.compile_one(src,name,dest)
        require(products[name]!=b.EXPECTED[name],"missing change")
        print(name,products[name],flush=True)
    info=dict(builder=b.digest(Path(__file__)),rule=b.digest(HERE/"lowtap.glsl"),
              base_recipe=STOCK,sources=edited,experimental=products)
    with (OUT/"build.json").open("x") as f:
        f.write(json.dumps(info,indent=2,sort_keys=True)+"\n")
    print("Peak child KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    build()
