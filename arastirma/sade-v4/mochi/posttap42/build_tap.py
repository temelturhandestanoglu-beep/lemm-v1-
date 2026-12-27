"""Reproduce stock first, compile one experimental pre/post pair second. No Vulkan."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3] / "third_party/mochizuki"
LAB = Path("/workspace/scratch/mochi40")
OUT = LAB/"posttap42"
SH = ROOT/"linux/shaders/rdna2"
GL = OUT/"bin/glslang"
BASE = Path("dlssnr-amd/shaders-rdna2/temporal")
NAMES = ("temporal_pre_fp32nh.spv","temporal_post_fp32h16.spv","temporal_pre_fp32.spv")
EXPECTED = dict(zip(NAMES,(
    "982baa630740d2e06d8dd4fe577b3ed7866f040f4046c932dad1671f3ccbe2f0",
    "628f6791f1a92557bfdbd6ed331c6f6168bf1ceac0a534a3cb6e6e131c6dd39f",
    "6e214dfa047246eb169c9751739f964581b70198a98daa53d673529ae5f91cb4")))
COMPILER = "6f7b6b2a89822998094393c3561f3f60add01311885cd72b53b500a625de9f24"
ARCHIVE = "b9b1f96acb898a62251b171f7695efcecfc206a530299054071919b06820f657"
UNROLL = ROOT/"windows/build/unroll_glsl.py"


def require(ok,why):
    if not ok:
        raise ValueError(why)


def digest(p):
    require(p.is_file() and not p.is_symlink(),"missing or linked "+str(p))
    with p.open("rb") as f:
        from hashlib import file_digest
        return file_digest(f,"sha256").hexdigest()


def inputs():
    files = [UNROLL, ROOT/"windows/build/build_network.py",ROOT/"LICENSE",ROOT/"LICENSE-rdna3",
             SH/"pipelines.json",SH/"fswin_t.comp",*sorted((SH/"include").glob("*.glsl")),
             *sorted((ROOT/"windows/shaders/passes/include").glob("*.glsl"))]
    require(digest(UNROLL)=="0776514aa94ba19f9679018603170b389b83f4fe1ad7463f5188e8cd4d551142",
            "unroll helper")
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


def patched(name,original):
    if name=="temporal_history.glsl":
        return original+"\n"+(HERE/"recipient.glsl").read_text()+"\n"
    if name=="image_input.glsl":
        before = "const vec3 hist = nr_history_5tap"
        after = "const vec3 sample42 = nr_history_5tap"
        marker = "#if NR_TEMPORAL_HPASS\n        vec3 hpost = hist;"
        call = "const vec3 hist = pt42recipient(nr_tex,nr_motion,nr_history,uv,mv,extent,rgba.rgb,sample42);"
    elif name=="fswin_imgout.glsl":
        before = "const vec3 hist=nr_history_5tap"
        after = "const vec3 sample42=nr_history_5tap"
        marker = "#endif\n        // ex2(x * -log2 e)"
        call = "const vec3 hist = pt42recipient(nr_src,nr_motion,nr_history,uv,mv,extent,base,sample42);"
    else:
        raise ValueError("no other edits")
    require(original.count(before)==original.count(marker)==1,"source mismatch in "+name)
    return original.replace(before,after).replace(marker,"        "+call+"\n"+marker)


def compile_one(src,name,dest):
    require(name in NAMES,"unsupported shader name")
    table = json.loads((SH/"pipelines.json").read_text())
    chosen = table["variants"][name[:-4]]
    base = table["pipelines"][chosen["base"]]
    require(base["source"]=="fswin_t.comp","wrong source")
    defs = base["defines"]+chosen["add"]
    flags = ["-I"+str(src/"include"),"-I"+str(ROOT/"windows/shaders/passes/include")]
    pre = dest/(name[:-4]+".pre.comp")
    cmd = [GL,"-E",*flags,*["-D"+d for d in defs],src/base["source"]]
    pre.write_text(subprocess.check_output(cmd,text=True))
    subprocess.run([sys.executable,"-B",UNROLL,pre,pre],check=True)
    subprocess.run([GL,"-V","--target-env","vulkan1.3",*flags,pre,"-o",dest/name],check=True)
    subprocess.run(["spirv-val","--target-env","vulkan1.3",dest/name],check=True)
    return digest(dest/name)


def compile_all():
    require(OUT.resolve()==OUT and digest(GL)==COMPILER and digest(OUT/"glslang219.tar.gz")==ARCHIVE,
            "glslang CI pin")
    ceiling = resource.getrlimit(resource.RLIMIT_AS)[1]
    cap = 400_000_000 if ceiling==resource.RLIM_INFINITY else min(ceiling,400_000_000)
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
    os.environ["TMPDIR"] = str(OUT)
    sources = inputs()
    for model in ("small","silver"):
        require({n:digest(LAB/"assets"/model/BASE/n) for n in NAMES}==EXPECTED,model+" package")
    rec = dict(builder=digest(Path(__file__)),rule=digest(HERE/"recipient.glsl"),sources=sources,
               compiler=COMPILER,archive=ARCHIVE,validator=digest(Path(shutil.which("spirv-val"))),
               stock={},posttap={})
    for mode in ("stock","posttap"):
        dest = OUT/mode
        dest.mkdir()
        src = dest/"src"
        shutil.copytree(SH,src)
        if mode=="posttap":
            for filename in ("temporal_history.glsl","image_input.glsl","fswin_imgout.glsl"):
                f = src/"include"/filename
                f.write_text(patched(filename,f.read_text()))
        for name in NAMES:
            result = compile_one(src,name,dest)
            if mode=="stock":
                require(result==EXPECTED[name] and all((dest/name).read_bytes()==
                        (LAB/"assets"/model/BASE/name).read_bytes() for model in ("small","silver")),
                        "stock mismatch "+name)
            else:
                require(result!=EXPECTED[name],"inactive patch "+name)
            rec[mode][name] = result
            print(mode,name,result,flush=True)
    require(inputs()==sources and digest(HERE/"recipient.glsl")==rec["rule"],"sources changed")
    with (OUT/"build.json").open("x") as f:
        f.write(json.dumps(rec,indent=2,sort_keys=True)+"\n")
    print("Peak child RSS KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    compile_all()
