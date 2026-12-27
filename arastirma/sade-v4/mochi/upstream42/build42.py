"""Compile and verify three independent variants in the external scratch tree only."""
from hashlib import sha256
import argparse
from pathlib import Path
import json
import shutil
import subprocess
import tempfile

D=Path(__file__).resolve().parent
ROOT=D.parents[3]
FAST=ROOT/"third_party/mochizuki/windows/shaders/renodx-fast"
SPAR="9c496366f1591ba1f6b13e0fbe47ac8db9ddce1ad6e28adb71a8b6c5af64a803"
VARIANTS=("gauss42","spline42","expand42")
NAMES=("renodx_il_sade.spv","renodx_il_sade_ga.spv")
PATH=Path("/workspace/scratch/mochi40/upstream42")
SOURCE=Path("/workspace/scratch/spar36/spar/v.comp")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def require(ok,text):
    if not ok:
        raise ValueError(text)


def variant(name,base):
    require(name in VARIANTS and sha256(base.encode()).hexdigest()==SPAR,"wrong Spar or variant")
    entry=base.index("void level_both(")
    pull=base.index("void pull_both(",entry)
    first=base.index("    level_both(DP6,",pull)
    fine=base.index("    level_both(DP5,",first)
    if name=="gauss42":
        i=base.index("            const float rel = nk",entry,pull)
        j=base.index("\n",base.index("            wb[k] *=",i,pull))
        support=(D/"gauss42.glsl").read_text()
        return base[:entry]+support+base[entry:i]+"            wb[k] *= gate42(nk,near,l);"+base[j:]
    helpers="#define "+name.upper()+" 1\n"+(D/"grid42.glsl").read_text()
    begin=base.index("\n",first)+1
    if name=="spline42":
        return (base[:entry]+helpers+base[entry:first]+
                "    sample42(level_size(6),p,1,bil,near,m,plain);\n"+base[begin:])
    return (base[:entry]+helpers+base[entry:begin]+
            "    expand42(level_size(6),p,bil,near,m,e);\n"+base[fine:])


def build(out=PATH,source=SOURCE,verify=True):
    require(out.resolve().name=="upstream42" and not out.resolve().is_relative_to(ROOT),"private output only")
    require(digest(source)==SPAR,"Spar digest")
    base=source.read_text()
    tools={k:Path(shutil.which(k)).resolve() for k in ("glslangValidator","spirv-val")}
    evidence=dict(base=SPAR,tools={k:digest(v) for k,v in tools.items()},
                  files={f:digest(D/f) for f in ("gauss42.glsl","grid42.glsl","probe.comp","build42.py")},
                  methods={})
    pairs={}
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as work:
        root=Path(work)
        def compile_one(src,dst,flags):
            subprocess.run([tools["glslangValidator"],"-V","--target-env","vulkan1.3",*flags,
                            "-I"+str(FAST),"-I"+str(D),src,"-o",dst],check=True)
            subprocess.run([tools["spirv-val"],"--target-env","vulkan1.3",dst],check=True)
        for name in ("spar",*VARIANTS):
            folder=root/name
            folder.mkdir()
            code=folder/"v.comp"
            code.write_text(base if name=="spar" else variant(name,base))
            for i,key in enumerate(NAMES):
                flags=["-DLEMMY_SADE"]+(["-DNR_STYLE_GRADE_CLOSED"] if i else [])
                compile_one(code,folder/key,flags)
            hashes={key:digest(folder/key) for key in NAMES}
            entry=evidence["methods"][name]=dict(source=digest(code),bindings=hashes)
            if name=="spar":
                prior=json.loads((D.parent/"three/build.json").read_text())["modes"]["spar"]["hash"]
                require(all(prior[k]==digest(source.parent/k)==v for k,v in hashes.items()),"Spar compiler mismatch")
                continue
            test=root/(name+".spv")
            compile_one(D/"probe.comp",test,["-D"+name.upper()])
            entry["probe"]=digest(test)
            pairs[name]=dict(path="upstream42/"+name,strength="3",bindings=hashes)
        bundle={"pairs42.json":pairs,"build.json":evidence}
        for key,value in bundle.items():
            (root/key).write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
        for name in (*VARIANTS,*(n+".spv" for n in VARIANTS),*bundle):
            item=root/name
            if verify:
                if item.is_dir():
                    require({f.name:digest(f) for f in item.iterdir()}==
                            {f.name:digest(f) for f in (out/name).iterdir()},"changed shader")
                else:
                    require(digest(out/name)==digest(item),"changed product "+name)
            else:
                require(not (out/name).exists(),"refusing overwrite "+name)
                item.rename(out/name)
        for key in bundle:
            if verify:require(digest(D/key)==digest(out/key),"changed record "+key)
            else:
                with (D/key).open("xb") as f:f.write((out/key).read_bytes())
    return pairs


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    a=p.parse_args()
    print(json.dumps(build(verify=not a.write),indent=2))
