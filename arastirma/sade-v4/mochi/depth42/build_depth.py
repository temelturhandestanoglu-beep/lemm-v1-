"""Derive only the depth diagnostic from the pinned 320×320 CPU laboratory host."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys


HERE = Path(__file__).resolve().parent
MOCHI = HERE.parent
LAB = Path("/workspace/scratch/mochi40")
ROOT = LAB / "depth42"
BASE = LAB / "large/build"
OUT = ROOT / "build"
SOURCE = {
    "batch/build_batch.py":"2fdf949c9fc666b1f3ea19207685dfbb1894e8097c1e290a62df93dba31562ff",
    "build.py":"bab8e62fe5260d91b8cf0c9cfc71fa657c83f102a4a33fe203b859139d8fc301",
    "../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp":
        "edc82c3eeb16f3e59f26e5b4e6ca1380d86e60f98b2d016eb805e83105cf076b",
    "../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp":
        "1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053",
    "../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp":
        "76901f318587b1c09249b25760cd054b3e9e83134543ac9a65974a5f477e8594",
}


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(path):
    check(path.is_file() and not path.is_symlink(),"unexpected file "+str(path))
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def helper(rel,pin):
    path = MOCHI/rel
    check(sha(path)==pin,"changed "+rel)
    spec = importlib.util.spec_from_file_location("_depth_"+path.stem,path)
    obj = importlib.util.module_from_spec(spec)
    before = sys.path[:]
    try:
        spec.loader.exec_module(obj)
    finally:
        sys.path[:] = before
    return obj


def inputs():
    for name,pin in SOURCE.items():
        check(sha(MOCHI/name)==pin,"changed "+name)
    bb = helper("batch/build_batch.py",SOURCE["batch/build_batch.py"])
    check(Path(bb.b.__file__).resolve()==MOCHI/"build.py","wrong build.py")
    bb.verify_inputs(BASE)
    return bb


DEPTH_COPY = r"""
void readGuide(Frame& z) {
    // GENERAL after the stage. The second staging plane is never the upload source.
    transition(z.gpu.cmd,z.image,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
               all,rw,transfer,VK_ACCESS_TRANSFER_READ_BIT);
    VkBufferImageCopy c{};
    c.bufferOffset=z.plane;
    c.bufferRowLength=z.pitch/4;
    c.imageExtent={side,side,1};
    c.imageSubresource=layer;
    vkCmdCopyImageToBuffer(z.gpu.cmd,z.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,z.staging,1,&c);
    // finish(colour) will cover both transfer writes with its HOST_READ barrier and fence.
}
"""

CONFIG = r"""    Frame guide{gpu};
    cfg.frame_format=VK_FORMAT_R32_SFLOAT;
    guide.create(cfg,cfg.frame_format);
    require(guide.texel==4 && guide.pitch>=side*4,"Bad guide pitch");
    const bool inverted=job.map=="inverted", gain=job.policy=="gain";
    const auto closeFile=[](std::FILE* f){ std::fclose(f); };
    std::unique_ptr<std::FILE,decltype(closeFile)> depths(
        std::fopen((job.output+".r32").c_str(),"wbx"),closeFile);
    require(bool(depths),"Cannot exclusively create R32F");
    std::printf("GUIDE map=%s policy=%s inverted=%u\n",
                job.map.c_str(),job.policy.c_str(),unsigned(inverted));
    bool previous=false;
    for(unsigned t=0;t<frames;++t){
        const bool present=job.map!="none" && !(job.map=="gap" && t==3);
        const bool bound=present && (!gain || strength=="3");
        const bool paired=bound && previous;
        if(present) std::memset(guide.mapped+guide.plane,0xa5,guide.plane);"""

PAINT = r"""            if(present){
                const unsigned start=job.map=="wrong" ? 88u-8u*t : 32u+8u*t;
                const bool nearPlane=!bare && x>=start && x<start+24 && y>20 && y<300;
                const float value=nearPlane!=inverted ? .25f : .75f;
                std::memcpy(guide.mapped+y*guide.pitch+4*x,&value,sizeof(value));
            }"""

FRAME = r"""        f.depth_gain_only=gain;
        f.depth_inverted=inverted;
        if(present) {
            f.depth=upload(guide);
            require(f.depth.format==VK_FORMAT_R32_SFLOAT && f.depth.image && f.depth.full_image() &&
                    (f.depth.usage&VK_IMAGE_USAGE_SAMPLED_BIT),"Invalid depth frame");
        }
        std::printf("input t=%u depth=%u\n",t,unsigned(present));"""

POST = r"""        const auto facts=stage.facts();
        const auto path=stage.depth_path();
        require(ran==calls && stage.pass_path()==2 && facts.interleaved && facts.motion &&
                !facts.fast_fallback && !facts.il_missing && !facts.hdr_mode &&
                facts.il_depth_bound==bound && facts.il_depth_used==paired &&
                path==(paired?2u:bound?1u:0u),"Unexpected guide path or graph");
        if(present) readGuide(guide);
        finish(colour);
        if(present){
            for(unsigned y=0;y<side;++y){
                const auto row=guide.mapped+y*guide.pitch;
                require(std::memcmp(row,row+guide.plane,side*4)==0,"R32F readback mismatch");
                require(std::fwrite(row+guide.plane,1,side*4,depths.get())==side*4,"R32F write failed");
            }
        }
        std::printf("guide t=%u readback=%u bound=%u used=%u path=%u\n",t,unsigned(present),
                    unsigned(facts.il_depth_bound),unsigned(facts.il_depth_used),path);
        previous=bound;"""


def generate(bb):
    src = bb.generate((BASE/"trained.cpp").read_text())
    check(hashlib.sha256(src.encode()).hexdigest() ==
          "4c32a8f38617e563741327279e5a333567b1511972aede1cecbb3e179eaf8dea","unexpected batch template")

    def edit(old,new):
        nonlocal src
        check(src.count(old)==1,"host anchor "+old)
        src = src.replace(old,new)

    edit("struct Job { std::string shaders, strength, scene, output; };",
         DEPTH_COPY+"\nstruct Job { std::string shaders, strength, scene, map, policy, output; };")
    edit("    for(unsigned t=0;t<frames;++t){",CONFIG)
    anchor = "            std::memcpy(motion.mapped+y*motion.pitch+4*x,mv,sizeof(mv));"
    edit(anchor,anchor+"\n"+PAINT)
    anchor = "        f.motion_scale_x=f.motion_scale_y=1.f/side;"
    edit(anchor,anchor+"\n"+FRAME)
    edit("        stage.record(gpu.cmd,f,net);","        const auto ran=stage.record(gpu.cmd,f,net);")
    edit("        finish(colour);",POST)
    edit("    require(std::fclose(raw.release())",r'''    require(std::fclose(depths.release())==0,"R32F flush failed");
    require(std::fclose(raw.release())''')
    edit("argc>=7 && (argc-3)%4==0","argc>=9 && (argc-3)%6==0")
    edit("trained_batch ROOT small|silver SHADERS 1|2|3 stripe|bare OUT.rgba [SHADERS POWER SCENE OUT.rgba ...]",
         "depth ROOT small|silver SHADERS 1|2|3 stripe|bare MAP gain|full OUT.rgba [...]")
    edit("i<argc;i+=4","i<argc;i+=6")
    edit("Job job{argv[i],argv[i+1],argv[i+2],argv[i+3]};",r'''Job job{argv[i],argv[i+1],argv[i+2],argv[i+3],argv[i+4],argv[i+5]};
        require(job.map=="none" || job.map=="normal" || job.map=="inverted" ||
                job.map=="wrong" || job.map=="gap","Unknown map");
        require(job.policy=="gain" || job.policy=="full","Unknown policy");''')
    edit("TRAINED_BATCH_PASS","TRAINED_DEPTH_PASS")
    return src


def identity(bb):
    check(OUT.resolve(strict=True)==OUT and os.access(OUT/"depth",os.X_OK),"private executable")
    check((OUT/"depth.cpp").read_text()==generate(bb),"generated host changed")
    return dict(builder=sha(Path(__file__)),source=SOURCE,base=bb.PINS,core=bb.CORE,helper=bb.GPU,
                tools=bb.TOOLS,products={file:sha(OUT/file) for file in ("depth.cpp","depth.o","depth")})


def checked():
    info = identity(inputs())
    check(sha(HERE/"build.json")==sha(OUT/"build.json") and
          json.loads((HERE/"build.json").read_text())==info,"build changed")
    return info


def limit():
    resource.setrlimit(resource.RLIMIT_AS,(600_000_000,600_000_000))


def compile_host():
    bb = inputs()
    check(ROOT.resolve()==ROOT,"private path")
    OUT.mkdir(parents=True)
    src,obj,exe = [OUT/n for n in ("depth.cpp","depth.o","depth")]
    src.write_text(generate(bb))
    b = bb.b
    flags = [a.replace(str(b.CORE),str(BASE/"core")) for a in b.compile_args(BASE)[:-len(b.SOURCES)]]
    objects = [BASE/f for f in bb.PINS if f.endswith(".o")]
    env = dict(os.environ,TMPDIR=str(OUT))
    for cmd in ([*flags,"-c",src,"-o",obj],
                [flags[0],obj,*objects,"-pthread","-ldl","-l:libvulkan.so.1","-o",exe]):
        subprocess.run(cmd,check=True,env=env,cwd=OUT,preexec_fn=limit)
    info = identity(inputs())
    (OUT/"build.json").write_text(json.dumps(info,sort_keys=True,indent=2)+"\n")
    if (HERE/"build.json").exists():
        checked()
    print(info["products"],"peak child KiB",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__=="__main__":
    compile_host()
