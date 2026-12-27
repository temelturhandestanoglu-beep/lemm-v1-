"""Build only the pinned diagnostic single-pass host. No Vulkan execution."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MOCHI = HERE.parents[1]
LAB = Path("/workspace/scratch/mochi40")
ROOT = LAB / "direct41"
BASE = LAB / "large/build"
OUT = ROOT / "build"
INPUTS = {
    "../one/direct.hpp": "abbed53dcd99896718e96862337b1d3513d035040ca6d01e37684a83debea057",
    "batch/build_batch.py": "2fdf949c9fc666b1f3ea19207685dfbb1894e8097c1e290a62df93dba31562ff",
    "build.py": "bab8e62fe5260d91b8cf0c9cfc71fa657c83f102a4a33fe203b859139d8fc301",
}
PRODUCTS = ("direct.cpp", "direct.o", "direct")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    check(path.is_file() and not path.is_symlink(), "expected regular file "+str(path))
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def helper(file, pin):
    path = MOCHI / file
    check(sha(path) == pin, "modified helper "+file)
    spec = importlib.util.spec_from_file_location("_direct_"+path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    before = sys.path[:]
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path[:] = before
    return mod


def inputs():
    for file, pin in INPUTS.items():
        check(sha(MOCHI / file) == pin, "reference changed "+file)
    bb = helper("batch/build_batch.py", INPUTS["batch/build_batch.py"])
    check(Path(bb.b.__file__).resolve() == MOCHI / "build.py", "foreign build import")
    bb.verify_inputs(BASE)
    return bb


SETTINGS = r"""    // Resulting settings of direct.hpp at 1.00, before constructing the only stage.
    s.passes_mode=0;
    s.passes=1;
    s.fast_method=0;
    s.fast_interleaved_passes=s.fast_interleaved_preset=2;
    s.fast_sade=0;
    s.frame_reuse=false;
    s.fast_strength=1.f;
    require(s.nr_enabled && s.intensity==1.f && s.style==0 && !s.frame_reuse &&
            !s.passes_mode && s.passes==1 && s.fast_sade==0,"Unexpected direct settings");
    const unsigned steps=small?77u:153u;
    require(rt.network_steps()==steps && rt.model_width()==side && rt.model_height()==side &&
            rt.live_features()==0,"Invalid graph or warm start");
    Stage stage(gpu,cfg);
    constexpr unsigned frames=8;
    unsigned histories=0,total=0;
    std::printf("DIRECT mode=0 passes=1 sade=0 reuse=0 strength=1 scene=%s frames=8 live=0\n",
                bare?"bare":"stripe");
    std::unique_ptr<std::FILE,decltype(&std::fclose)> raw(std::fopen(output,"wbx"),&std::fclose);
    require(bool(raw),"Cannot exclusively create RGBA");
"""

END = r"""    require(std::fclose(raw.release())==0,"RGBA flush failed");
    require(total==8 && histories==7 && rt.live_features()==1,"End counters");
    VK_OK(vkResetCommandBuffer(gpu.cmd,0));
    rt.release_feature(1);
    rt.forget_history();
    require(rt.live_features()==0,"Feature release failed");
}
}
int main(int argc,char** argv)
try {
    require(argc==6 && (std::string(argv[3])=="small" || std::string(argv[3])=="silver") &&
            (std::string(argv[4])=="stripe" || std::string(argv[4])=="bare"),
            "direct ROOT RENODX_DIR small|silver stripe|bare OUT.rgba");
    const auto enabled=[](const char* key,const char* want){
        return std::getenv(key) && std::string(std::getenv(key))==want;
    };
    require(enabled("VK_INSTANCE_LAYERS","VK_LAYER_KHRONOS_validation") &&
            enabled("VK_LAYER_ENABLES","VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT"),
            "Missing validation");
    {
        Gpu gpu;
        try { gpu.open(false); }
        catch(const std::exception& e){ throw Unsupported(e.what()); }
        checkWave(gpu);
        run(gpu,argv[1],argv[2],std::string(argv[3])=="small",std::string(argv[4])=="bare",argv[5]);
    }
    std::puts("DIRECT_PASS calls=8 resets=1 history=7 live=0");
    return 0;
}
catch(const Unsupported& e){ std::fprintf(stderr,"UNSUPPORTED: %s\n",e.what()); return 77; }
catch(const std::exception& e){ std::fprintf(stderr,"FAIL: %s\n",e.what()); return 1; }
"""


def generate(text):
    check(hashlib.sha256(text.encode()).hexdigest() ==
          "21fc350e2cdb120688de19739ba711467ced6d7b798f5c2cbfac7328fbccd548", "unexpected host")
    def edit(old, new):
        nonlocal text
        check(text.count(old) == 1, "source anchor "+old)
        text = text.replace(old, new)
    edit("#include <fstream>", "#include <memory>")
    edit("bool small,unsigned frames)", "bool small,bool bare,const char* output)")
    text = text[:text.index("    s.passes_mode=true;")] + SETTINGS + text[text.index("    for(unsigned t=0;t<frames;++t){"):]
    edit("f.reset=t%28==0;", "f.reset=t==0;")
    edit("            nr::EngineFrame e{};", r'''            require(!calls && pass==0 && reset==(t==0) && !nm.use && !nm.raw &&
                    !nm.history.image && !nm.motion.image,"Unexpected direct path");
            nr::EngineFrame e{};''')
    edit("e.motion=nm.use?nm.motion:f.motion;", "e.motion=f.motion;")
    edit("e.motion_scale_y=nm.use?1.f:1.f/side;", "e.motion_scale_y=1.f/side;")
    edit("            if(nm.history.image) e.history=nm.history;\n", "")
    edit("            if(nm.raw) controls.intensity=1.f;\n            rt.set_style_grade(!nm.raw);",
         "            rt.set_style_grade(true);")
    edit('            require(result.frame.network_dispatches>0,"No graph dispatch");', r'''            require(result.frame.network_dispatches==steps && result.history_consumed==(t!=0),
                    "Wrong dispatch count or temporal history");
            std::printf("call frame=%u slot=%u reset=%u history=%u dispatches=%u\n",
                        t,pass,unsigned(reset),unsigned(result.history_consumed),steps);''')
    edit('''        stage.record(gpu.cmd,f,net);
        require(stage.sade_active()==3 && calls==(f.reset?2u:1u),"Requested Sade version inactive or call count changed");''',
         r'''        const auto ran=stage.record(gpu.cmd,f,net);
        const auto facts=stage.facts();
        require(ran==1 && calls==1 && stage.pass_path()==1 && !stage.sade_active() &&
                !facts.interleaved && !facts.sade && !facts.fast_fallback && !facts.il_missing &&
                !facts.fast_passes && !facts.hdr_mode && facts.motion &&
                rt.live_features()==1 && histories==t && dispatches==steps,"Direct frame mismatch");
        total+=calls;''')
    edit('            if(raw.is_open()) raw.write(reinterpret_cast<const char*>(row),side*4);',
         '            require(std::fwrite(row,1,side*4,raw.get())==side*4,"RGBA write failed");')
    return text[:text.index("    if(raw.is_open()) raw.close();")] + END


def limit():
    resource.setrlimit(resource.RLIMIT_AS, (600_000_000, 600_000_000))


def identify():
    bb = inputs()
    check(OUT.resolve(strict=True) == OUT, "redirected build")
    check((OUT/"direct.cpp").read_text() == generate((BASE/"trained.cpp").read_text()), "derived source")
    check(os.access(OUT/"direct", os.X_OK), "non-executable binary")
    return dict(builder=sha(Path(__file__)), inputs=INPUTS, core=bb.CORE, helper=bb.GPU, tools=bb.TOOLS,
                base=bb.PINS, products={name:sha(OUT / name) for name in PRODUCTS})


def checked():
    info = identify()
    check(sha(HERE/"build.json") == sha(OUT/"build.json") and
          json.loads((HERE/"build.json").read_text()) == info, "changed build")
    return info


def compile_host():
    bb = inputs()
    check(ROOT.resolve() == ROOT, "private path required")
    OUT.mkdir(parents=True)
    src, obj, exe = (OUT / name for name in PRODUCTS)
    src.write_text(generate((BASE/"trained.cpp").read_text()))
    b = bb.b
    flags = [a.replace(str(b.CORE), str(BASE/"core")) for a in b.compile_args(BASE)[:-len(b.SOURCES)]]
    env = dict(os.environ, TMPDIR=str(OUT))
    objects = [BASE/f for f in bb.PINS if f.endswith(".o")]
    for cmd in ([*flags, "-c", src, "-o", obj],
                [flags[0], obj, *objects, "-pthread", "-ldl", "-l:libvulkan.so.1", "-o", exe]):
        subprocess.run(cmd, check=True, env=env, cwd=OUT, preexec_fn=limit)
    info = identify()
    (OUT/"build.json").write_text(json.dumps(info, sort_keys=True, indent=2)+"\n")
    if (HERE/"build.json").exists():
        checked()
    print(info["products"], "peak child KiB", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    compile_host()
