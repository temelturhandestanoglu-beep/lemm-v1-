"""9-frame slot displacement experiment. Build only, no graph or Vulkan calls."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

D = Path(__file__).resolve().parent
M = D.parents[1]
sys.path[:0] = [str(M/"batch"),str(M)]
import build_batch as proof
import build as b

PROOF = "2fdf949c9fc666b1f3ea19207685dfbb1894e8097c1e290a62df93dba31562ff"
SOURCE = "4c32a8f38617e563741327279e5a333567b1511972aede1cecbb3e179eaf8dea"
LIMIT = 500_000_000
N = 320
FRAME = N*N*4
COUNT = 9
PRIMITIVES = r"""
struct FileClose { void operator()(std::FILE* f) const { std::fclose(f); } };
using Exclusive=std::unique_ptr<std::FILE,FileClose>;
static Exclusive open_file(const std::string& path) {
    Exclusive f(std::fopen(path.c_str(),"wbx"));
    require(bool(f),"Cannot exclusively create data file");
    return f;
}
"""
CHECKER = r"""
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <vector>
constexpr unsigned side=320;
struct Plane {
    std::vector<unsigned char> v=std::vector<unsigned char>(side*side*4);
    unsigned char* mapped=v.data();
    unsigned pitch=side*4;
};
int main(){
    Plane colour,motion;
    for(bool bare:{false,true}){
        for(unsigned t=0;t<8;++t){
            @OLD@
            for(auto p:{colour.mapped,motion.mapped})
                if(std::fwrite(p,1,side*side*4,stdout)!=side*side*4) return 2;
        }
        for(unsigned t=0;t<9;++t){
            @NEW@
            for(auto p:{colour.mapped,motion.mapped})
                if(std::fwrite(p,1,side*side*4,stdout)!=side*side*4) return 2;
        }
    }
    return std::fflush(stdout);
}
"""


def generate(src):
    b.check(sha256(src.encode()).hexdigest()==SOURCE,"unverified parent")
    def edit(old,new):
        nonlocal src
        b.check(src.count(old)==1, "unexpected source anchor " + old)
        src=src.replace(old,new)
    begin=src.index("        for(unsigned y=0;y<side;++y) for(unsigned x=0;x<side;++x){")
    end=src.index("        VK_OK(vkResetCommandBuffer(gpu.cmd,0));",begin)
    before=src[begin:end]
    b.check(before.count("t%28")==3,"unexpected motion clock")
    delayed="        const unsigned k=t ? t-1 : 0;\n"+before.replace("t%28","k%28")
    checker=CHECKER.replace("@OLD@",before).replace("@NEW@",delayed)
    edit(before,delayed+r'''        std::printf("source frame=%u original=%u reset=%u\n",t,k,unsigned(t==0));
        for(auto plane:{&colour,&motion}) for(unsigned y=0;y<side;++y)
            require(std::fwrite(plane->mapped+y*plane->pitch,1,side*4,inputs.get())==side*4,
                    "Input trace write failed");
''')
    edit("struct Job {", PRIMITIVES+"struct Job {")
    edit('''    std::unique_ptr<std::FILE,decltype(&std::fclose)> raw(
        std::fopen(job.output.c_str(),"wbx"),&std::fclose);
    require(bool(raw),"Cannot exclusively create RGBA");''',
         '''    auto raw=open_file(job.output);
    auto inputs=open_file(job.output+".inputs");''')
    edit('    require(histories==7 && rt.live_features()==2,',
         '''    require(std::fclose(inputs.release())==0,"Input trace flush failed");
    require(histories==8 && rt.live_features()==2,''')
    edit("constexpr unsigned frames=8;","constexpr unsigned frames=9;")
    edit("frames=8 live=0","frames=9 live=0")
    edit("calls=9 history=7 live=0","calls=10 history=8 live=0")
    edit("TRAINED_BATCH_PASS","TRAINED_OFFSET_PASS")
    edit("trained_batch ROOT", "trained_offset ROOT")
    return src,checker


def restrict_child():
    resource.setrlimit(resource.RLIMIT_AS,(LIMIT,LIMIT))


def compile_host(lab):
    base = lab/"large/build"
    out = lab/"offset41"
    b.check(not out.is_relative_to(b.REPO) and b.sha(Path(proof.__file__))==PROOF,"build identity")
    proof.verify_inputs(base)
    source,checker=generate(proof.generate((base/"trained.cpp").read_text()))
    out.mkdir()
    src=out/"trained_offset.cpp"
    fixture=out/"check_inputs.cpp"
    src.write_text(source)
    fixture.write_text(checker)
    flags = [a.replace(str(b.CORE), str(base/"core")) for a in b.compile_args(base)[:-len(b.SOURCES)]]
    def cc(args):
        subprocess.run(args,env=dict(os.environ,TMPDIR=str(out)),check=True,preexec_fn=restrict_child)
    obj=out/"trained_offset.o"
    cc([*flags, "-c", src, "-o", obj])
    inputs=[base / name for name in proof.PINS if name.endswith(".o")]
    cc([flags[0], obj, *inputs, "-pthread", "-ldl", "-l:libvulkan.so.1", "-o", out/"trained_offset"])
    cc([flags[0], "-std=c++20","-O0",fixture,"-o",out/"check_inputs"])
    proof.verify_inputs(base)
    rec=dict(program=b.sha(Path(__file__)),proof=PROOF,source=SOURCE,inputs=proof.PINS,core=proof.CORE,
             helper=proof.GPU,tools=proof.TOOLS,
             compiler=subprocess.check_output([flags[0],"--version"],text=True).splitlines()[0],
             products={f.name:b.sha(f) for f in (src,fixture,obj,out/"trained_offset",out/"check_inputs")})
    (out/"build.json").write_text(json.dumps(rec,sort_keys=True,indent=2)+"\n")
    print(json.dumps(rec["products"],indent=2),flush=True)
    print("compiler peak KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    compile_host(p.parse_args().lab.resolve(strict=True))
