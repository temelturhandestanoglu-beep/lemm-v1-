"""Derive the isolated eight-frame batch harness without running it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build as b

PINS = {
    "trained.cpp": "21fc350e2cdb120688de19739ba711467ced6d7b798f5c2cbfac7328fbccd548",
    "trained": "cfc237a0c07df0537ee37e5e76593ba21ef45cc9c385ea2898ec723791456c41",
    "nr_runtime.o": "8599dfe4066f3aa0913ac560f3908cb1e2937bb4cdeb76bce72f6cfc459c33b7",
    "nr_native_plan.o": "ec6bfe11bb946567f732237d020fc630304d066d9bd73428179b9b6b0b74ceb7",
    "nr_renodx.o": "8150931ada74e717f1d14452b3911d47dde642b51451485a0370696098061be3",
    "wave32.h": "4027626e9590bcc8e2a12b2f7c8bf357e5969ac5a65d9bb02322070bb107c98c",
    "seq_scrub.h": "df79c3044858b8c6427800664e11a9c2bceadee4dbd7fdf53a63119f1de57d59",
    "stage_stats.h": "eec1519fa32a6aa38a61afc5ee25fdabd026366c29aca00cd4051892cce970f5",
}
CORE = "b24f8f127c4c74c215479768550bc0abc4d022d43527a56b15ca7e439d9d17d7"
TOOLS = "c8acb4427785807d7584122e5729b91f263c7a03dd82c236416e7d6fde68976a"
GPU = "e1a7060d77bd066700fd3c81b555f98e649fc200bd093a8656951dd753049e12"

MAIN = r"""
}
}
int main(int argc,char** argv)
try {
    require(argc>=7 && (argc-3)%4==0 &&
            (std::string(argv[2])=="small" || std::string(argv[2])=="silver"),
            "trained_batch ROOT small|silver SHADERS 1|2|3 stripe|bare OUT.rgba [SHADERS POWER SCENE OUT.rgba ...]");
    std::vector<Job> jobs;
    for(int i=3;i<argc;i+=4) {
        Job job{argv[i],argv[i+1],argv[i+2],argv[i+3]};
        require(job.strength=="1" || job.strength=="2" || job.strength=="3","Bad strength");
        require(job.scene=="stripe" || job.scene=="bare","Bad scene");
        require(!job.output.empty() && !job.shaders.empty(),"Missing path");
        for(const auto& previous: jobs) require(previous.output!=job.output,"Duplicate path");
        jobs.push_back(job);
    }
    const auto enabled=[](const char* key,const char* want){
        return std::getenv(key) && std::string(std::getenv(key))==want;
    };
    require(enabled("VK_INSTANCE_LAYERS","VK_LAYER_KHRONOS_validation") &&
            enabled("VK_LAYER_ENABLES","VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT"),
            "Validation and synchronization checks required");
    {
        Gpu gpu;
        try { gpu.open(false); }
        catch(const std::exception& e){ throw Unsupported(e.what()); }
        checkWave(gpu);
        run(gpu,argv[1],std::string(argv[2])=="small",jobs);
    }
    std::printf("TRAINED_BATCH_PASS blocks=%zu\n",jobs.size());
    return 0;
}
catch(const Unsupported& e){ std::fprintf(stderr,"UNSUPPORTED: %s\n",e.what()); return 77; }
catch(const std::exception& e){ std::fprintf(stderr,"FAIL: %s\n",e.what()); return 1; }
"""


def verify_inputs(base):
    for name, pin in PINS.items():
        path = base / name
        b.check(not path.is_symlink() and b.sha(path) == pin, "changed " + name)
    files = sorted(f for f in (base / "core").rglob("*") if f.is_file())
    rows = "".join(b.sha(f)+" "+f.relative_to(base).as_posix()+"\n" for f in files)
    b.check(hashlib.sha256(rows.encode()).hexdigest() == CORE, "changed core")
    b.check(b.sha(b.RUNTIME) == TOOLS and b.sha(b.REPO / "tests/reno_gpu216_vk.cpp") == GPU,
            "unexpected flags or helpers")


def generate(source):
    b.check(hashlib.sha256(source.encode()).hexdigest() == PINS["trained.cpp"], "unexpected host")
    def edit(old, new):
        nonlocal source
        b.check(source.count(old) == 1, "source anchor " + old)
        source = source.replace(old, new)
    edit("#include <fstream>", "#include <memory>")
    edit("void run(Gpu& gpu,const char* root,const char* shaders,bool small,unsigned frames)", """
struct Job { std::string shaders, strength, scene, output; };
void run(Gpu& gpu,const char* root,bool small,const std::vector<Job>& jobs)""")
    edit("    StageConfig cfg{};\n    cfg.shaders=shaders;", r"""    const unsigned steps=small?77u:153u;
    require(rt.network_steps()==steps && rt.model_width()==side && rt.model_height()==side,
            "Network extent or step count mismatch");
    constexpr unsigned frames=8;
    for(size_t index=0;index<jobs.size();++index){
        const auto& job=jobs[index];
        require(rt.live_features()==0,"Leaked feature before block");
        std::printf("BLOCK_BEGIN index=%zu strength=%s scene=%s frames=8 live=0\n",
                    index,job.strength.c_str(),job.scene.c_str());
        {
    StageConfig cfg{};
    cfg.shaders=job.shaders.c_str();""")
    edit('    const std::string strength=std::getenv("SADE_STRENGTH")?std::getenv("SADE_STRENGTH"):"3";',
         '    const auto& strength=job.strength;')
    edit('const bool bare = std::getenv("MOCHI_BARE") != nullptr;', 'const bool bare = job.scene=="bare";')
    edit('''    std::ofstream raw;
    if (auto path=std::getenv("SADE_RGBA")) {
        raw.exceptions(std::ios::failbit|std::ios::badbit);
        raw.open(path,std::ios::binary);
    }''', '''    std::unique_ptr<std::FILE,decltype(&std::fclose)> raw(
        std::fopen(job.output.c_str(),"wbx"),&std::fclose);
    require(bool(raw),"Cannot exclusively create RGBA");''')
    edit("        f.reset=t%28==0;", "        f.reset=t==0;")
    edit('            require(result.frame.network_dispatches>0,"No graph dispatch");', r'''            require(pass==(t==0?calls:t%2) && reset==(t==0),"Unexpected slot or reset");
            require(result.frame.network_dispatches==steps,"Wrong graph dispatch count");
            require(result.history_consumed==(t!=0),"Wrong temporal consumption");
            std::printf("call frame=%u slot=%u reset=%u history=%u dispatches=%u\n",
                        t,pass,unsigned(reset),unsigned(result.history_consumed),steps);''')
    edit("        finish(colour);", '''        require(rt.live_features()==2 && histories==t && dispatches==calls*steps,
                "Per-frame history, features or dispatch mismatch");
        finish(colour);''')
    edit('            if(raw.is_open()) raw.write(reinterpret_cast<const char*>(row),side*4);',
         '            require(std::fwrite(row,1,side*4,raw.get())==side*4,"RGBA write failed");')
    source = source[:source.index("    if(raw.is_open()) raw.close();")] + r'''    require(std::fclose(raw.release())==0,"RGBA flush failed");
    require(histories==7 && rt.live_features()==2,"End-of-block history mismatch");
    // finish() waited for every submission. Release command references before the stage.
    VK_OK(vkResetCommandBuffer(gpu.cmd,0));
    rt.release_feature(1);
    rt.release_feature(2);
    rt.forget_history();
    require(rt.live_features()==0,"Feature release failed");
        } // Stage and both frame allocations gone
        std::printf("BLOCK_END index=%zu calls=9 history=7 live=0\n",index);
        std::fflush(stdout);
    }''' + MAIN
    return source


def compile_host(lab):
    base = lab / "large/build"
    out = lab / "batch"
    b.check(not out.is_relative_to(b.REPO), "private destination required")
    verify_inputs(base)
    text = generate((base / "trained.cpp").read_text())
    out.mkdir()
    src = out / "trained_batch.cpp"
    src.write_text(text)
    flags = [a.replace(str(b.CORE), str(base/"core")) for a in b.compile_args(base)[:-len(b.SOURCES)]]
    env = dict(os.environ, TMPDIR=str(out))
    obj = out / "trained_batch.o"
    subprocess.run([*flags, "-c", src, "-o", obj], env=env, check=True)
    inputs = [base / name for name in PINS if name.endswith(".o")]
    subprocess.run([flags[0], obj, *inputs, "-pthread", "-ldl", "-l:libvulkan.so.1", "-o", out / "trained_batch"],
                   env=env, check=True)
    verify_inputs(base)
    rec = dict(program=b.sha(Path(__file__)), inputs=PINS, core=CORE, helper=GPU, tools=TOOLS,
               compiler=subprocess.check_output([flags[0],"--version"], text=True).splitlines()[0],
               products={f.name:b.sha(f) for f in (src, obj, out / "trained_batch")})
    (out / "build.json").write_text(json.dumps(rec, sort_keys=True, indent=2)+"\n")
    print(json.dumps(rec["products"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    compile_host(parser.parse_args().lab.resolve(strict=True))
