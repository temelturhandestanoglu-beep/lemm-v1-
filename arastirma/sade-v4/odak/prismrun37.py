"""PRISM37. lock compiles only. prepare is the first full input, run alone calls the networks."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
from types import SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
R = SimpleNamespace(**runpy.run_path(str(D/"phaseveilrun.py")))
require, read, digest, write = R.require, R.read, R.digest, R.write
RATES = (30, 60)
NETS = ("base", "alt")
W, H = 368, 208
LENGTH = {30: 13, 60: 25}
CASES = tuple(f"{v}/{c}/{g}" for v in ("normal", "mirror")
              for c in ("rgb", "bgr") for g in ("exact", "spill"))
PINS = {
    "SELECT37.md": "918d0898d0e1aac857aa5d5d4129488cffd839ff3509de28c993ae7711c80353",
    "PRISM37-PLAN.md": "238a99a92284780d46d31758fb18064a83ab5f114d99dc1045ed42e5fb9c3a77",
    "evidence/drift35a_methods.json": "375d8e84cb87de3959007d392b816d0ff151ee853568d4ce2d12ac1cff9940fb",
    "phaseveilrun.py": "26c5c3d321596afa904aae136cd69aa58b781cdde49c5945aa44c262bf231e88",
    "../../../tests/fast217.cpp": "a60b0b87e79df7132ae9adab0c02b0b2b20a5b1da137cd151f7c02683b58444d",
}
STAGE = "78877389d2e3aa727d5b7a0cfc2bdb2c463927d5b1d82a331b6f4eae3425d5f8"
LAB = "8f9aa6bb778a92195bb074711cfe006e46cc89328be71bc7ca7ac22329a17348"
SELECTION = "evidence/selection37.json"
FAMILIES = {"mast35": ("davit", "cleat"), "spar36": ("spar", "yard", "jib"),
            "ballast37": ("ballast", "fender", "mooring")}
REQUIRED = ("PRISM37.md", "prism37.py", "test_prism37.py", "prismrun37.py", "test_prismrun37.py", "PRISMRUN37.md",
            "prismscore37.py", "test_prismscore37.py", "PRISMSCORE37.md", "phaseveilscore.py",
            "lanternrun27.py", "prismcheck37.py", "prismcheck37.cpp", "test_prismcheck37.py",
            "select37.py", "test_select37.py", "SELECT37.md", SELECTION)


def sources(extra=()):
    for f, pin in PINS.items():
        R.verify(D/f, pin)
    for f in extra:
        require((D/f).resolve().is_relative_to(D) and not Path(f).is_absolute(), "extra source path")
    return {**R.sources(), **PINS, **{k: digest(D/k) for k in (*REQUIRED, *extra)}}


def methods(controls, selection):
    candidate = selection["selected_row"]
    name = selection["selected"]
    require(selection["strength"] == 3. and name == candidate["name"] and re.fullmatch("[a-z][a-z0-9_]*", name)
            and name != "mast" and not name.endswith("_clean"), "selection or name")
    for k in ("source_sha256", "spv_sha256"):
        require(candidate[k] == selection["selected_program"][k], "selection and program differ")
    family = selection["selected_program"]["family"]
    require(name in FAMILIES.get(family, ()), "unknown family or candidate")
    rows = [[r for r in controls if r["name"] == label] for label in ("V3", "mast")]
    require(all(len(rr) == 1 for rr in rows), "two controls required")
    rows = [rr[0] for rr in rows]+[candidate]
    require(len({r["source_sha256"] for r in rows}) == 3
            and len({tuple(r["spv_sha256"][k] for k in R.PAIR) for r in rows}) == 3, "duplicate program")
    return rows


def counts():
    frame = {str(rate): 2*len(CASES)*n for rate, n in LENGTH.items()}
    calls = {k: n+2*len(CASES) for k, n in frame.items()}
    f, c = sum(frame.values()), sum(calls.values())
    require((f, c) == (608, 640), "schedule")
    return dict(strength=3., version=3, size=[W, H], rates=list(RATES), cases=list(CASES),
                frames_by_rate=frame, calls_by_rate=calls, frames_per_method=f, calls_per_method=c,
                frames=f*6, calls=c*6)


def generator():
    import prism37 as p
    require((p.W, p.H, p.AGES, p.MARGIN) == (W, H, 6, 5), "geometry")
    for rate in RATES:
        require(p.length(rate) == LENGTH[rate] and tuple(p.cases(rate)) == CASES, "case layout")
    return p


def once(text, old, new):
    require(text.count(old) == 1, "unexpected host fragment")
    return text.replace(old, new)


def fixture(length):
    src = (R.ROOT/"tests/fast217.cpp").read_text()
    helper = src.split("// Odd period so both alternating slots", 1)
    require(len(helper) == 2, "fixture boundary")
    return once(helper[0], "W = 128, H = 72, Length = 12",
                f"W = {W}, H = {H}, Length = {length}")+"}\n"


def instrument(stage):
    token = 'require(pass < 2 && calls < 2, "Unexpected network call");'
    return once(stage, token, token+"""
            require(i==0 ? reset && pass==calls : !reset && calls==0 && pass==(i&1u),
                    "PRISM37 wrong slot or reset");""")


CPU = r"""
int main(int argc,char** argv)try{
    require(argc==2 && !std::filesystem::exists(argv[1]),"new input path");
    std::ofstream out(argv[1],std::ios::binary);
    for(int k=0;k<8;++k){
        set37(k);
        for(int side=0;side<2;++side)for(unsigned t=0;t<Length;++t){
            Frame c(12),m(28),z(44);
            paintLab(c,m,z,t,side==0);
            c.write(out);m.write(out);z.write(out);
        }
    }
    out.close();require(bool(out),"input write");
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
"""

CHECK = r"""
std::ifstream gold37;
void paintLab(Frame& c,Frame& m,Frame& z,unsigned i,bool front){
    raw37(c,m,z,i,front);
    std::array<char,4*W> buf;
    for(const auto* frame:{&c,&m,&z})for(unsigned y=0;y<H;++y){
        gold37.read(buf.data(),buf.size());
        require(bool(gold37) && !std::memcmp(buf.data(),frame->mapped+y*frame->pitch,buf.size()),
                "PRISM37 plane differs from CPU");
    }
}
"""

MAIN = r"""
int main(int argc,char** argv)try{
    require(argc==7 && !std::filesystem::exists(argv[3]),"net inputs output V3 mast selected");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    std::ofstream out(argv[3],std::ios::binary);require(bool(out),"RGB file");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::array<Played,16> ref;
    int frames=0,calls=0;
    for(int method=0;method<3;++method){
        const char* folder=argv[4+method];
        std::string name=std::filesystem::path(folder).filename().string();
        require(method==0?name=="V3":method==1?name=="mast":name!="V3" && name!="mast","order");
        states.clear();
        gold37.clear();gold37.open(argv[2],std::ios::binary);require(bool(gold37),"input file");
        for(int k=0;k<8;++k){
            set37(k);
            for(int side=0;side<2;++side){
                Setup setup{"PRISM37",true,false,0,false,side?4:5,false};
                auto p=play(gpu,net,tap,folder,std::vector<Choice>(Length,{V3,3.f}),0,Length,setup);
                require(p.rgb.size()==Length && p.shown.size()==Length && p.inputs.size()==Length
                     && p.version.size()==Length && p.restarts.size()==Length,"frame count");
                if(method)equalInputs(ref[2*k+side],p);
                int taken=0;
                for(unsigned t=0;t<Length;++t){
                    require(p.version[t]==3u && p.inputs[t].size()==(t?1u:2u),"fallback or count");
                    require(p.restarts[t]==std::vector<bool>(t?1u:2u,!t),"restart");
                    require(p.rgb[t].size()==3*W*H && p.shown[t].size()==3*W*H,"frame dimensions");
                    taken+=int(p.inputs[t].size());
                    out.write(reinterpret_cast<const char*>(p.rgb[t].data()),p.rgb[t].size());
                }
                require(bool(out),"RGB write");
                frames+=int(Length);calls+=taken;
                std::cout<<"PRISM37 "<<name<<' '<<k<<' '<<side<<' '<<Length<<' '<<taken<<std::endl;
                if(!method){p.rgb.clear();ref[2*k+side]=std::move(p);}
            }
        }
        require(gold37.peek()==EOF && gold37.eof() && !gold37.bad(),"input length");
        gold37.close();
    }
    out.close();require(bool(out),"RGB close");
    std::cout<<"PRISMEND "<<frames<<' '<<calls<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
"""


def harness(scene, length, cpu):
    if cpu:
        dry = once(R.P.DRY, "W=384,H=216,Length=12", f"W={W},H={H},Length={length}")
        return R.P.HEAD+"#include <cstdlib>\n"+dry+"namespace {\n"+scene+"\n}\n"+CPU
    return (R.P.HEAD+'#include <cstdlib>\n#include "lab.inc"\nnamespace {\n#define paintLab raw37\n'+scene+
            "\n#undef paintLab\n"+CHECK+"\n}\n"+MAIN)


def staging(old, orchard, rows, p):
    R.verify(old/"stage.inc", STAGE)
    R.verify(old/"lab.inc", LAB)
    src, copies = {}, {}
    for rate in RATES:
        scene = p.scene(rate)
        path = str(rate)+"/"
        src[path+"stage.inc"] = instrument((old/"stage.inc").read_text())
        src[path+"fast217_fixture.inc"] = fixture(LENGTH[rate])
        src[path+"cpu.cpp"] = harness(scene, LENGTH[rate], True)
        src[path+"surface.cpp"] = harness(scene, LENGTH[rate], False)
        copies[path+"lab.inc"] = old/"lab.inc", LAB
    for net in NETS:
        f = net+".spv"
        copies[f] = old/f, orchard["generated"][f]
    for row in rows:
        prefix = "methods/"+row["name"]+"/"
        copies[prefix+"v.comp"] = Path(row["source"]), row["source_sha256"]
        for f, h in orchard["binaries"].items():
            folder = row["directory"] if f in R.PAIR else rows[0]["directory"]
            copies[prefix+f] = Path(folder)/f, row["spv_sha256"].get(f, h)
    return src, copies


def recipe(old, extra):
    pins = sources(extra)
    orchard = R.archived()[0]
    selection = read(D/SELECTION)
    rows = methods(read(D/"evidence/drift35a_methods.json"), selection)
    family = selection["selected_program"]["family"]
    path = "evidence/drift"+family[-2:]+"a_methods.json"
    require(selection["sources"][path] == digest(D/path)
            and [r for r in read(D/path) if r["name"] == rows[2]["name"]] == rows[2:],
            "selection and development row differ")
    pins[path] = digest(D/path)
    for r in rows:
        require(r == R.method(r["name"], r["directory"], r["source"], orchard["binaries"]), "method identity")
    p = generator()
    code, copies = staging(old, orchard, rows, p)
    tags = {k: sha256(v.encode()).hexdigest() for k, v in code.items()}
    for f, (source, pin) in copies.items():
        R.verify(source, pin)
        tags[f] = pin
    names = [r["name"] for r in rows]
    cfg = dict(**counts(), names=names, candidate=names[-1], methods=rows, sources=pins,
               selection_sha256=pins[SELECTION], orchard=str(old), generated=tags, device=orchard["device"],
               extra=list(extra), plan=p.plan())
    return cfg, code, copies


def compiled(root):
    return {f"{rate}/{exe}": digest(root/str(rate)/exe) for rate in RATES for exe in ("cpu", "surface")}


def check_stage(root, cfg):
    actual = {str(p.relative_to(root)): digest(p) for p in root.rglob("*")
              if p.is_file() and p.suffix in (".inc", ".comp", ".spv", ".cpp")}
    require(actual == cfg["generated"], "staged file list or content")


def lock(old, root, extra=()):
    root, old = Path(root).resolve(), Path(old).resolve()
    cfg, code, copies = recipe(old, extra)
    for path in (R.ROOT, old, *(r["directory"] for r in cfg["methods"])):
        require(not root.is_relative_to(path), "separate scratch folder required")
    root.mkdir(parents=True, exist_ok=False)
    for f, text in code.items():
        (root/f).parent.mkdir(exist_ok=True, parents=True)
        with (root/f).open("x") as out:
            out.write(text)
    for f, (source, pin) in copies.items():
        (root/f).parent.mkdir(exist_ok=True, parents=True)
        R.copy(source, root/f, pin)
    check_stage(root, cfg)
    compiler = os.environ.get("CXX", "g++")
    commands = []
    for rate in RATES:
        stage = root/str(rate)
        commands.extend([[compiler, "-std=c++20", "-O2", str(stage/"cpu.cpp"), "-o", str(stage/"cpu")],
                         [compiler, "-std=c++20", "-O1", "-pthread", "-I"+str(R.CORE), "-I"+str(stage),
                          "-Itests", "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
                          str(stage/"surface.cpp"), str(R.CORE/"nr_renodx.cpp"), "-l:libvulkan.so.1",
                          "-o", str(stage/"surface")]])
    for cmd in commands:
        R.invoke(*cmd)
    check_stage(root, cfg)
    require(recipe(old, extra)[0] == cfg, "changed during compilation")
    return write(root/"lock.json", dict(**cfg, compiled=compiled(root), commands=commands,
                                       compiler=R.invoke(compiler, "--version").splitlines()[0]))


def locked(root, pin):
    R.verify(root/"lock.json", pin)
    cfg = read(root/"lock.json")
    expect = recipe(Path(cfg["orchard"]), cfg["extra"])[0]
    require({k: cfg[k] for k in expect} == expect and cfg["compiled"] == compiled(root), "lock mismatch")
    check_stage(root, cfg)
    return cfg


def inspect_input(stream, rate, cases, shape, length, planes=None):
    """Only a post-lock caller supplies the actual scene. Other calls can re-hash the raw archive."""
    h, w = shape
    layout = ((np.dtype("u1"), (h, w, 4)), (np.dtype("<f2"), (h, w, 2)), (np.dtype("<f4"), (h, w)))
    full, rows = sha256(), {}
    for case in cases:
        sides = rows[case] = [[], []]
        for side in range(2):
            for t in range(length):
                arrays = None if planes is None else planes(rate, case, t, event=(side == 0))
                if planes is not None:
                    require(arrays is not None and len(arrays) == 3, "plane count")
                tags = []
                for k, (dtype, dims) in enumerate(layout):
                    raw = stream.read(h*w*4)
                    label = f"{rate} {case} {side} {t} {k}"
                    require(len(raw) == h*w*4, "short input "+label)
                    if arrays is not None:
                        a = arrays[k]
                        require(a.dtype == dtype and a.shape == dims and a.tobytes() == raw, "plane mismatch "+label)
                    full.update(raw)
                    tags.append(sha256(raw).hexdigest())
                sides[side].append(tags)
    require(not stream.read(1), "trailing input")
    return dict(sha256=full.hexdigest(), frames=rows)


def twins(data):
    for case in CASES:
        slow, fast = [data[str(rate)]["frames"][case] for rate in RATES]
        for side in (0, 1):
            for t, item in enumerate(slow[side]):
                require(item[::2] == fast[side][2*t][::2], "cross-rate colour/depth")
        if case.endswith("/exact"):
            other = case.removesuffix("/exact")+"/spill"
            for rate in RATES:
                frames = data[str(rate)]["frames"]
                a, b = frames[case], frames[other]
                require(a[1] == b[1] and a[0][0] == b[0][0], "bare or reset mismatch")
                require(all(x[::2] == y[::2] for x, y in zip(a[0], b[0], strict=True)), "guide changed RGB/depth")


def game(root, planes=None):
    data = {}
    for rate in RATES:
        with (root/str(rate)/"inputs.bin").open("rb") as stream:
            data[str(rate)] = inspect_input(stream, rate, CASES, (H, W), LENGTH[rate], planes)
    twins(data)
    return data


def prepare(root, lock_pin):
    root = Path(root).resolve()
    cfg = locked(root, lock_pin)
    for path in [root/"prepared.json", *(root/str(rate)/"inputs.bin" for rate in RATES)]:
        require(not os.path.lexists(path), "existing input")
    for rate in RATES:
        stage = root/str(rate)
        R.invoke(stage/"cpu", stage/"inputs.bin")
    data = game(root, generator().planes)
    require(locked(root, lock_pin) == cfg, "changed during preparation")
    return write(root/"prepared.json", dict(**cfg, manifest_sha256=lock_pin, input=data))


def inspect(root, prepared_pin):
    root = Path(root).resolve()
    R.verify(root/"prepared.json", prepared_pin)
    cfg = read(root/"prepared.json")
    lock_pin = cfg["manifest_sha256"]
    base = locked(root, lock_pin)
    require(cfg == dict(**base, manifest_sha256=lock_pin, input=game(root)), "prepared identity")
    return cfg


def shape(rate):
    return (3, len(CASES), 2, LENGTH[rate], H, W, 3)


def read_rgb(path, layout):
    require(path.stat().st_size == int(np.prod(layout)), "RGB8 length")
    return np.memmap(path, mode="r", dtype=np.uint8, shape=layout)


def stem(net, rate):
    require(net in NETS and rate in RATES, "network or rate")
    return net+str(rate)


def blocks(root, net, fps):
    """Yield (case, [method, event/bare, local t, screen y,x,RGB]) read-only views."""
    a = read_rgb(Path(root)/(stem(net, fps)+".bin"), shape(fps))
    for i, case in enumerate(CASES):
        yield case, a[:, i]


# The seven ordered startup records in CUTFIX35, with only their two timing values free.
STARTUP = (
    "stage: 368x208 (network 368x208), SDR (legacy codec), frame format 37",
    "stage: the frame copied in, the answer copied out",
    "stage: Detail stability reads the motion vectors in place",
    None,
    "stage: Interleaved depth preference on (depth mode 1)",
    "stage: Interleaved reads the game's depth (VkFormat 100, 368x208, layout 1 -> 1)",
    "stage: Fast 2 display rule: Sade")
TIME = r"fast first use 368x208: pipelines [0-9]+\.[0-9]{3} ms, images\+barriers [0-9]+\.[0-9]{3} ms \(CPU\)"


def validate_log(log, device, names, fps):
    lines = log.splitlines()
    n = LENGTH[fps]
    require(len(names) == 3 and names[:2] == ["V3", "mast"] and len(set(names)) == len(names), "names")
    require(len(lines) == 3+len(names)*(len(STARTUP)+16) and lines[0] == device, "device or line count")
    require(re.fullmatch(r"maintenance4=1 storageExtendedFormats=[01] storageReadWithoutFormat=[01] "
                         r"storageWriteWithoutFormat=1", lines[1]), "Vulkan features")
    i = 2
    for name in names:
        for item in STARTUP:
            pat = re.escape("[nr] RenoDX ")+(TIME if item is None else re.escape(item))
            require(re.fullmatch(pat, lines[i]), f"{name} startup {i+1}")
            i += 1
        for k in range(8):
            for side in (0, 1):
                require(lines[i] == f"PRISM37 {name} {k} {side} {n} {n+1}", "case or reset order")
                i += 1
    require(lines[i] == f"PRISMEND {48*n} {48*(n+1)}", "capture total")


def files(root, cfg, net, rate):
    tag = stem(net, rate)
    path, log = root/(tag+".bin"), root/(tag+".txt")
    validate_log(log.read_text(), cfg["device"], cfg["names"], rate)
    result = {}
    full = sha256()
    raw = read_rgb(path, shape(rate))
    for method in raw:
        full.update(method)
    for i, case in enumerate(CASES):
        result[case] = {name: sha256(method[i]).hexdigest() for name, method in zip(cfg["names"], raw, strict=True)}
    return dict(log=digest(log), trace=full.hexdigest(), cases=result)


def capture(root, prepared_pin):
    root = Path(root).resolve()
    cfg = inspect(root, prepared_pin)
    for f in ["run.json", *(stem(net, fps)+s for net in NETS for fps in RATES for s in (".bin", ".txt"))]:
        require(not os.path.lexists(root/f), "existing output "+f)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NR_IL_", "NR_RDX_", "NR_RENODX_"))
           and k != "SADE_HUE_TEST"}
    env.update(NR_RDX_DIRECT_READBACK="1", LP_NUM_THREADS="1")
    folders = [root/"methods"/name for name in cfg["names"]]
    outputs = {}
    for net in NETS:
        group = outputs[net] = {}
        for rate in RATES:
            stage, tag = root/str(rate), stem(net, rate)
            R.verify(stage/"inputs.bin", cfg["input"][str(rate)]["sha256"])
            R.verify(stage/"surface", cfg["compiled"][str(rate)+"/surface"])
            check_stage(root, cfg)
            log = R.invoke(stage/"surface", root/(net+".spv"), stage/"inputs.bin", root/(tag+".bin"),
                           *folders, env=env)
            with (root/(tag+".txt")).open("x") as f:
                f.write(log)
            record = group[str(rate)] = files(root, cfg, net, rate)
            print(tag, record["trace"], flush=True)
    require(inspect(root, prepared_pin) == cfg, "changed during capture")
    return write(root/"run.json", dict(**cfg, prepared_sha256=prepared_pin, files=outputs))


def verify(root, prepared_pin=None, record_pin=None):
    """Optional pins allow local integrity checks. Published identity requires the two external SHAs."""
    root = Path(root).resolve()
    if record_pin is not None:
        R.verify(root/"run.json", record_pin)
    result = read(root/"run.json")
    if prepared_pin is None:
        prepared_pin = result["prepared_sha256"]
    cfg = inspect(root, prepared_pin)
    outputs = {net: {str(rate): files(root, cfg, net, rate) for rate in RATES} for net in NETS}
    require(result == dict(**cfg, prepared_sha256=prepared_pin, files=outputs), "capture identity")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    p = commands.add_parser("lock")
    p.add_argument("orchard")
    p.add_argument("root")
    p.add_argument("--extra", action="append", default=[])
    for cmd in ("prepare", "inspect", "run", "verify"):
        p = commands.add_parser(cmd)
        p.add_argument("root", type=Path)
        p.add_argument("lock_sha" if cmd == "prepare" else "prepared_sha")
        if cmd == "verify":
            p.add_argument("record_sha")
    args = ap.parse_args()
    if args.command == "lock":
        result = lock(args.orchard, args.root, args.extra)
    elif args.command == "prepare":
        result = prepare(args.root, args.lock_sha)
    elif args.command == "inspect":
        inspect(args.root, args.prepared_sha)
        result = args.prepared_sha
    elif args.command == "run":
        result = capture(args.root, args.prepared_sha)
    else:
        verify(args.root, args.prepared_sha, args.record_sha)
        result = args.record_sha
    print(result)


if __name__ == "__main__":
    main()
