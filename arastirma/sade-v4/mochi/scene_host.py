"""Derive a scene-input-only test host. No Vulkan calls in preparation or --verify."""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess

import numpy as np


def sibling(name):
    spec = importlib.util.spec_from_file_location("scene_host_" + name, Path(__file__).with_name(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b = sibling("build")
s = sibling("scenes")
LAB = Path("/workspace/scratch/mochi40")
OUT = LAB / "scenehost41"
FIXED = (1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3)
TRANSITION = (1, 1, 1, 2, 3, 1, 3, 2, 1, 1)
RAW = {
    "S0": "d0f959c79259a3588a97052243283f396b9d15e98afe136e0be25e61cecfd338",
    "S1": "122d76ed0b350f06a2fd511d65c501692400a16c697333dfa461cd5ead88559e",
}
OBJECTS = {
    "nr_runtime.o": "8599dfe4066f3aa0913ac560f3908cb1e2937bb4cdeb76bce72f6cfc459c33b7",
    "nr_native_plan.o": "ec6bfe11bb946567f732237d020fc630304d066d9bd73428179b9b6b0b74ceb7",
    "nr_renodx.o": "8150931ada74e717f1d14452b3911d47dde642b51451485a0370696098061be3",
}
ORIGINAL = "21fc350e2cdb120688de19739ba711467ced6d7b798f5c2cbfac7328fbccd548"
CPU = {
    "trained.cpp": ORIGINAL,
    "cpu.json": "6f446410ee233868987d83c5a6ea7310cbb7c8c520d14bc5119fa4546ffb4fab",
    "wave32.h": "4027626e9590bcc8e2a12b2f7c8bf357e5969ac5a65d9bb02322070bb107c98c",
    **OBJECTS,
}
MANIFEST = "89ba7b784f85d19ee5c64d389c353a12b7dcad392ea117a4e5cbce878ea68d16"


def checked(path, pin):
    b.check(s.sha(path) == pin, f"Changed input: {path}")
    return pin


def pack(x, mv):
    """C order, then two planes per frame: RGBA8, little-endian RG16F (dx,dy)."""
    b.check(x.ndim == 5 and x.shape[-1] == 3 and x.dtype == np.uint8, "RGB8")
    b.check(mv.shape == x.shape[:-1] + (2,) and mv.dtype == np.dtype("<f2"), "RG16F")
    b.check(np.isfinite(mv).all() and not mv[:, 0].any(), "Nonfinite or nonzero reset motion")
    buf = np.empty((*x.shape[:2], 2, *x.shape[2:4], 4), dtype=np.uint8)
    buf[:, :, 0, ..., :3] = x
    buf[:, :, 0, ..., 3] = 255
    buf[:, :, 1] = np.ascontiguousarray(mv).view(np.uint8)
    return buf


def verify_planes(buf, records):
    b.check(buf.shape == (3, 10, 2, 384, 640, 4) and buf.dtype == np.uint8, "Unexpected raw shape")
    b.check((buf[:, :, 0, ..., 3] == 255).all(), "Nonopaque alpha")
    for i, key in enumerate(s.NAMES):
        for name, values in (("x", buf[i, :, 0, ..., :3]), ("mv", buf[i, :, 1])):
            b.check(sha256(values.tobytes(order="C")).hexdigest() == records[key][name],
                    f"Raw plane mismatch: {key}/{name}")


def fixture(folder, out, verify):
    inp = folder / "output"
    checked(inp / "scenes.json", MANIFEST)
    manifest = s.verify(folder / "source", inp)
    result = {}
    for key in s.SETS:
        record = manifest["series"][key]
        target = out / (key + ".raw")
        with np.load(inp / (key + ".npz"), allow_pickle=False) as z:
            x, mv = z["x"], z["mv"]
            s.validate(key, z["ad"], x, mv, s.read(s.REF / "karma.json"))
            buf = pack(x, mv)
        digest = sha256(buf).hexdigest()
        b.check(digest == RAW[key], f"Unexpected packed values: {key}")
        if not verify:
            with target.open("xb") as f:
                buf.tofile(f)
        checked(target, digest)
        raw = np.memmap(target, dtype=np.uint8, mode="r", shape=buf.shape)
        verify_planes(raw, record["scenes"])
        result[key] = {"sha256": digest, "bytes": buf.nbytes, "source": record}
        del x, mv, buf, raw
    return result


READER = r'''
constexpr unsigned sceneW=640, sceneH=384, frameCount=30, rowBytes=4*sceneW;
constexpr size_t planeBytes=size_t(sceneH)*rowBytes;
static_assert(std::endian::native == std::endian::little);

struct Strength {
    bool transition;
    float fixed;

    explicit Strength(bool change): transition(change), fixed(3.f) {
        const char* value=std::getenv("SADE_STRENGTH");
        const char* preset=std::getenv("NR_IL_PRESET");
        require(!preset || std::string(preset)=="2","Expected NR_IL_PRESET unset or 2");
        if(transition){
            require(!value,"Unset SADE_STRENGTH for --transition");
            return;
        }
        if(!value) return;
        const std::string text=value;
        constexpr const char* allowed[]={@FIXED@};
        for(unsigned i=0;i<9;++i){
            if(text==allowed[i]){
                fixed=float(i+4)/4.f;
                return;
            }
        }
        throw std::runtime_error("Unsupported SADE_STRENGTH");
    }
    float at(unsigned t) const {
        constexpr float schedule[10]={@TRANSITION@};
        return transition?schedule[t%10]:fixed;
    }
    void describe() const {
        if(transition) std::puts("Sade slot=3 mode=transition");
        else std::printf("Sade slot=3 strength=%g\n",double(fixed));
    }
    void trace(unsigned t) const {
        std::printf("mode=transition frame=%u power=%g\n",t,double(at(t)));
    }
};

struct Fixture {
    std::vector<uint8_t> bytes;
    std::string group;

    void load(const char* path){
        std::ifstream file(path,std::ios::binary|std::ios::ate);
        bytes.resize(2*planeBytes*frameCount);
        require(file && file.tellg()==std::streamoff(bytes.size()),"Wrong scene file size");
        file.seekg(0);
        file.read(reinterpret_cast<char*>(bytes.data()),std::streamsize(bytes.size()));
        require(file.good(),"Short scene read");
        unsigned char digest[SHA256_DIGEST_LENGTH];
        require(SHA256(bytes.data(),bytes.size(),digest)!=nullptr,"SHA256");
        char hex[2*SHA256_DIGEST_LENGTH+1]={};
        for(size_t i=0;i<sizeof(digest);++i) std::snprintf(hex+2*i,3,"%02x",unsigned(digest[i]));
        if(std::string(hex)=="@S0@") group="S0";
        else if(std::string(hex)=="@S1@") group="S1";
        else throw std::runtime_error("Unexpected scene SHA-256");
        std::printf("scene=%s sha256=%s frames=30 input=640x384\n",group.c_str(),hex);
    }

    void copy(unsigned t,uint8_t* rgba,size_t cp,uint8_t* mv,size_t mp) const {
        require(t<frameCount && cp>=rowBytes && mp>=rowBytes && cp%4==0 && mp%4==0,"Frame/pitch");
        const auto src=bytes.data()+2*planeBytes*t;
        for(unsigned y=0;y<sceneH;++y){
            std::memcpy(rgba+y*cp,src+y*rowBytes,rowBytes);
            std::memcpy(mv+y*mp,src+planeBytes+y*rowBytes,rowBytes);
        }
    }

    // Padding differs on purpose. This branch never opens an instance or device.
    void checkInput() const {
        const size_t cp=rowBytes+64,mp=rowBytes+256;
        std::vector<uint8_t> rgba(cp*sceneH,0x5a), motion(mp*sceneH,0x5a);
        for(unsigned t=0;t<frameCount;++t){
            copy(t,rgba.data(),cp,motion.data(),mp);
            for(unsigned y=0;y<sceneH;++y){
                auto p=rgba.data()+y*cp, q=motion.data()+y*mp;
                auto src=bytes.data()+(size_t(t)*2*sceneH+y)*rowBytes;
                require(!std::memcmp(p,src,rowBytes) && !std::memcmp(q,src+planeBytes,rowBytes),"Row order");
                for(unsigned x=3;x<rowBytes;x+=4) require(p[x]==255,"Input alpha");
                for(size_t x=rowBytes;x<cp;++x) require(p[x]==0x5a,"Colour padding");
                for(size_t x=rowBytes;x<mp;++x) require(q[x]==0x5a,"Motion padding");
            }
        }
        std::puts("INPUT_ONLY_PASS");
    }
};
'''


def derive(text, files):
    b.check(sha256(text.encode()).hexdigest() == ORIGINAL, "Unexpected CPU source")

    def replace(old, new, count=1):
        nonlocal text
        b.check(text.count(old) == count, f"Unexpected source anchor: {old}")
        text = text.replace(old, new)

    reader = (READER.replace("@FIXED@", ",".join(f'"{x:g}"' for x in FIXED))
              .replace("@TRANSITION@", ",".join(map(str, TRANSITION))))
    for group in s.SETS:
        pin = files[group]["sha256"]
        b.check(len(pin) == 64 and bytes.fromhex(pin).hex() == pin, "Bad scene SHA")
        reader = reader.replace(f"@{group}@", pin)
    replace("#include <fstream>", "#include <fstream>\n#include <bit>\n#include <openssl/sha.h>")
    replace("constexpr unsigned side=320;", reader)
    replace("c.imageExtent={side,side,1};", "c.imageExtent={sceneW,sceneH,1};", 2)
    replace("out.width=out.height=side;", "out.width=sceneW; out.height=sceneH;")
    replace("bool small,unsigned frames)", "bool small,const Fixture& input,const Strength& power)")
    replace("config.width=config.height=side;", "config.width=sceneW; config.height=sceneH;")
    replace("cfg.width=cfg.height=cfg.nr_width=cfg.nr_height=side;",
            "cfg.width=cfg.nr_width=sceneW; cfg.height=cfg.nr_height=sceneH;")
    replace(text[text.index("    const std::string strength="):text.index("    s.fast_sade=3;")],
            "    s.fast_strength=power.at(0);\n    power.describe();\n")
    replace(text[text.index("    const bool bare ="):text.index("    std::ofstream raw;")],
            "    unsigned totalCalls=0,historyStart=0;\n")
    replace(text[text.index("    for(unsigned t=0;t<frames;"):text.index("        VK_OK(vkResetCommandBuffer")],
            '''    for(unsigned t=0;t<frameCount;++t){
        if(power.transition){
            const float next=power.at(t);
            if(s.fast_strength!=next){
                s.fast_strength=next;
                stage.set(s);
            }
            power.trace(t);
        }
        input.copy(t,colour.mapped,colour.pitch,motion.mapped,motion.pitch);
''')
    replace("f.reset=t%28==0;", '''f.reset=t%10==0;
        if(f.reset) historyStart=histories;
        std::printf("input_index=%u sequence=%u local=%u reset=%d\\n",t,t/10,t%10,int(f.reset));''')
    replace("f.motion_scale_x=f.motion_scale_y=1.f/side;",
            "f.motion_scale_x=1.f/sceneW; f.motion_scale_y=1.f/sceneH;")
    replace("e.motion_scale_x=e.motion_scale_y=nm.use?1.f:1.f/side;",
            "e.motion_scale_x=nm.use?1.f:f.motion_scale_x; e.motion_scale_y=nm.use?1.f:f.motion_scale_y;")
    replace("        finish(colour);", '''        totalCalls+=calls;
        if(t%10==9) require(histories>historyStart,"No history consumed in sequence");
        finish(colour);''')
    replace("y<side;", "y<sceneH;")
    replace("x<side;", "x<sceneW;")
    replace("row),side*4);", "row),rowBytes);")
    replace('    require(histories>0,', '''    require(totalCalls==33,"Incorrect total call count");
    require(histories>0,''')
    replace("    require(probe ||", '''    Fixture input;
    if(argc==3 && std::string(argv[1])=="--check-input"){
        input.load(argv[2]);
        input.checkInput();
        return 0;
    }
    if(argc==2 && (std::string(argv[1])=="--check-strength" || std::string(argv[1])=="--check-transition")){
        const Strength dry(std::string(argv[1])=="--check-transition");
        dry.describe();
        if(dry.transition) for(unsigned t=0;t<frameCount;++t) dry.trace(t);
        return 0;
    }
    const bool transition=argc==6 && std::string(argv[5])=="--transition";
    require(probe ||''')
    replace("argc==5 &&", "(argc==5 || transition) &&")
    replace('small|silver FRAMES");', '''small|silver INPUT.raw [--transition]");
    const Strength power(transition);
    if(!probe){
        require(!std::getenv("MOCHI_BARE"),"No bare mode for these inputs");
        input.load(argv[4]);
    }''')
    replace(text[text.index("    const auto count=std::stoul"):text.index('    std::puts("TRAINED_SMOKE_PASS')],
            '    run(gpu,argv[1],argv[2],std::string(argv[3])=="small",input,power);\n')
    return text


def compile_host(base, out):
    args = [a.replace(str(b.CORE), str(base / "core")) for a in b.compile_args(base)[:-len(b.SOURCES)]]
    env = dict(os.environ, TMPDIR=str(out))
    subprocess.run([*args, "-c", out/"trained.cpp", "-o", out/"scene.o"], env=env, check=True)
    subprocess.run([args[0], out/"scene.o", *[base/name for name in OBJECTS],
                    "-pthread", "-ldl", "-l:libvulkan.so.1", "-lcrypto", "-o", out/"trained"],
                   env=env, check=True)


def check_strengths(binary):
    """Exercise the actual CLI parser and frame schedule, returning before GPU construction."""
    env = os.environ.copy()
    for key in ("SADE_STRENGTH", "NR_IL_PRESET"):
        env.pop(key, None)
    for v in FIXED:
        args = dict(env, SADE_STRENGTH=f"{v:g}")
        line = subprocess.check_output([binary, "--check-strength"], text=True, env=args)
        b.check(line == f"Sade slot=3 strength={v:g}\n", f"Incorrect power: {v}")
    lines = subprocess.check_output([binary, "--check-transition"], text=True, env=env).splitlines()
    b.check(lines == ["Sade slot=3 mode=transition"] +
            [f"mode=transition frame={t} power={TRANSITION[t%10]}" for t in range(30)], "Bad schedule")


def build(base, scenes, out, verify=False):
    b.check(not out.is_relative_to(b.REPO.resolve()), "Use a private directory outside checkout")
    b.check(not out.resolve().is_relative_to(LAB / "scenehost"), "Preserve the 3-only build")
    if not verify:
        out.mkdir(parents=True, mode=0o700, exist_ok=True)
        b.check(not any(out.iterdir()), "New output directory required")
    for file, pin in CPU.items():
        checked(base / file, pin)
    meta = s.read(base / "cpu.json")
    for file, pin in meta["generated"].items():
        checked(base / file, pin)
    b.check(meta["embedded"] == b.inspect_host(base), "CPU embedded modules")
    checked(b.REPO / "tests/reno_gpu216_vk.cpp",
            "e1a7060d77bd066700fd3c81b555f98e649fc200bd093a8656951dd753049e12")
    files = fixture(scenes, out, verify)
    text = derive((base / "trained.cpp").read_text(), files)
    host = out / "trained.cpp"
    if not verify:
        host.write_text(text)
        compile_host(base, out)
    b.check(host.read_text() == text, "Derived source mismatch")
    products = {name: s.sha(out / name) for name in ("trained.cpp", "scene.o", "trained")}
    log = {"cpu": CPU, "inputs": files, "scenes_sha256": MANIFEST,
           "host": products, "order": list(s.NAMES), "resets": [0, 10, 20],
           "strengths": list(FIXED), "default": 3, "transition": list(TRANSITION),
           "shape": [3, 10, 2, 384, 640, 4],
           "files": {name: s.sha(Path(__file__).with_name(name)) for name in
                     ("build.py", "scenes.py", "cpu_host.py", "scene_host.py")}}
    manifest = out / "scene_host.json"
    if verify:
        b.check(s.read(manifest) == log, "Host manifest mismatch")
    # Strictly the CPU-side loader. No code path here requests a device or weights.
    check_strengths(out / "trained")
    for key in s.SETS:
        answer = subprocess.check_output([out/"trained", "--check-input", out/(key+".raw")], text=True)
        b.check(answer.splitlines() == [f"scene={key} sha256={files[key]['sha256']} frames=30 input=640x384",
                                       "INPUT_ONLY_PASS"], "Unexpected CPU input check")
    if not verify:
        manifest.write_text(json.dumps(log, sort_keys=True, indent=2)+"\n")
    return log


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=LAB / "large/build")
    p.add_argument("--scenes", type=Path, default=LAB / "scenes")
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    out = args.out.resolve()
    log = build(args.base.resolve(), args.scenes.resolve(), out, args.verify)
    print(out / "trained", log["host"]["trained"])
    for key, row in log["inputs"].items():
        print(key, row["bytes"], row["sha256"], "INPUT_ONLY_PASS")


if __name__ == "__main__":
    main()
