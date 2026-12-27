"""Cut 33 capture. Only the explicit run command may execute networks."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

import numpy as np

import cut33 as B
import phaseveilrun as R
from phaseveilrun import digest, read, require, verify, write

D = B.D
NETS = ("base", "alt")
CONTROL = ("V3", "pinion", "heddle")
RECIPE = "335f77406623edcb0d75f653aa1aadb5a5f463479b10262197e9b3ea5e377af9"
PINS = {
    "CUT33-PLAN.md": "34f0e7df46ed9d24c29faeb300007752249c816f1fe28ced8a6766c6ce0776b2",
    "cut33.py": "a4e3f22d4627bcd0c04624709efe8f86a9eddf1d12a835affc6baf34f240aab0",
    "test_cut33.py": "91bdef1bbfeae9564216e27470a21ec7d367184d7edd38e1253bb6501b7f26e9",
    "phaseveilrun.py": "26c5c3d321596afa904aae136cd69aa58b781cdde49c5945aa44c262bf231e88",
    "evidence/drift31_methods.json": "5755e33455e24ea8bc6ccdee3a8ae5e780d5d44320cf31890e7cfb7b2393afad",
    "evidence/harbor32a_record.json": "ab1883efe8a1d423687e239c1ca498a315ba3ee61dec15f0b64bdcb5e469e175",
}


def sources():
    for k, h in PINS.items():
        verify(D/k, h)
    recipe = B.recipe()
    require(sha256((json.dumps(recipe, indent=2)+"\n").encode()).hexdigest() == RECIPE, "Cut 33 recipe")
    return {**R.sources(), **recipe["sources"], **PINS,
            **{k: digest(D/k) for k in ("cutrun34.py", "test_cutrun34.py", "cutscore34.py", "test_cutscore34.py")}}


def controls():
    drift = read(D/"evidence/drift31_methods.json")
    harbor = read(D/"evidence/harbor32a_record.json")["methods"]
    rows = [drift[0], drift[-1], next(x for x in harbor if x["name"] == "heddle")]
    require(tuple(x["name"] for x in rows) == CONTROL and rows[0] == harbor[0], "control order")
    return rows


def identity(row):
    return row["source_sha256"], *(row["spv_sha256"][k] for k in R.PAIR)


def label(name):
    require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name)
            and not name.endswith("_clean"), "invalid method label")
    return name


def select(rows, candidate):
    """Collapse only exact identities. Never silently reinterpret a changed named control."""
    name = label(candidate["name"])
    for row in rows:
        if name == row["name"]:
            require(identity(candidate) == identity(row), "changed named control")
    for row in rows:
        if identity(row) == identity(candidate):
            require(row["name"] != "V3", "V3 is the reference")
            return dict(candidate=row["name"], methods=rows)
        require(row["spv_sha256"] != candidate["spv_sha256"], "same SPV pair, inconsistent source")
    return dict(candidate=name, methods=rows+[candidate])


def manifest(choice, source=None):
    pins = sources()
    orchard = R.archived()[0]
    binaries = orchard["binaries"]
    lock = dict(source_set_sha256=sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest(),
                nets={k: orchard["generated"][k+".spv"] for k in NETS})
    rows = controls()
    for row in rows:
        require(row == R.method(row["name"], row["directory"], row["source"], binaries), "control changed")
    name, sep, folder = choice.partition("=")
    label(name)
    if not sep:
        require(name in CONTROL and source is None, "expected a control or NAME=DIRECTORY")
        return {**select(rows, rows[CONTROL.index(name)]), **lock}
    require(folder, "empty directory")
    src = source or (R.V3 if name == "V3" else Path(folder)/"v.comp")
    return {**select(rows, R.method(name, folder, src, binaries)), **lock}


def checked_manifest(path, pin):
    verify(path, pin)
    doc = read(path)
    name = label(doc["candidate"])
    if name in CONTROL:
        expect = manifest(name)
    else:
        row = doc["methods"][-1]
        expect = manifest(name+"="+row["directory"], row["source"])
    require(doc == expect, "method list changed")
    return doc


def counts(n):
    lengths = {k: B.offset(k)+B.POST for k in B.ARMS}
    frames = sum(lengths.values())
    return dict(strength=3., version=3, size=[B.W, B.H], recipe_sha256=RECIPE, lengths=lengths,
                frames_per_method=frames, calls_per_method=frames+len(lengths),
                bytes_per_method=frames*B.H*B.W*3, frames=n*len(NETS)*frames,
                calls=n*len(NETS)*(frames+len(lengths)))


# Keep the preregistered scene text intact. Wrap just its symbol, so stage.inc calls
# the checking entry point, but the scene is evaluated only once per uploaded frame.
CHECK = r"""
std::ifstream gold33;
void paintLab(Frame& c,Frame& m,Frame& z,unsigned i,bool front){
    raw33(c,m,z,i,front);
    std::array<char,4*W> buf;
    for(const auto* frame:{&c,&m,&z})for(unsigned y=0;y<H;++y){
        gold33.read(buf.data(),buf.size());
        require(bool(gold33) && !std::memcmp(buf.data(),frame->mapped+y*frame->pitch,buf.size()),
                "Cut33 uploaded plane differs from CPU");
    }
}
"""

MAIN = r"""
int main(int argc,char** argv)try{
    require(argc==7 || argc==8,"net inputs.bin output.bin V3 pinion heddle [candidate]");
    require(!std::filesystem::exists(argv[3]),"new output path");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    std::ofstream out(argv[3],std::ios::binary);require(bool(out),"RGB file");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    const char* labels[]={"cold","a","b","join","repeat_a"};
    const char* control[]={"V3","pinion","heddle"};
    int frames=0,calls=0;
    std::array<Played,cutArms> ref;
    for(int m=0;m<argc-4;m++){
        std::string name=std::filesystem::path(argv[4+m]).filename().string();
        if(m<3)require(name==control[m],"control order");
        states.clear();
        gold33.clear();gold33.open(argv[2],std::ios::binary);require(bool(gold33),"CPU file");
        std::array<Played,cutArms> cur;
        for(int a=0;a<cutArms;a++){
            auto& p=cur[a];
            p=play33(gpu,net,tap,argv[4+m],a);
            if(m)equalInputs(ref[a],p);
            if(a)for(int j=0;j<cutPost;j++)
                require(p.shown.at(cutPrefix+j)==cur[0].shown[j],"common game RGB");
            if(a==3)for(int j=0;j<cutPrefix;j++)
                require(p.shown[j]==cur[j==cutPrefix-1?1:2].shown[j],"joined history");
            if(a==4){
                equalInputs(cur[1],p);
                require(p.rgb==cur[1].rgb,"A repeat RGB mismatch");
            }
            int taken=0;
            for(auto& row:p.inputs)taken+=int(row.size());
            for(auto& rgb:p.rgb)out.write(reinterpret_cast<const char*>(rgb.data()),rgb.size());
            require(bool(out),"RGB write");
            frames+=int(p.rgb.size());calls+=taken;
            std::cout<<"CUTARM "<<name<<' '<<labels[a]<<' '<<p.rgb.size()<<' '<<taken<<std::endl;
        }
        require(gold33.peek()==EOF && gold33.eof() && !gold33.bad(),"CPU input length");
        gold33.close();
        if(!m)ref=std::move(cur);
    }
    out.close();require(bool(out),"RGB close");
    std::cout<<"CUTDONE "<<frames<<' '<<calls<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
"""


def host():
    wrapped = "\n#define paintLab raw33\n"+B.SCENE+"\n#undef paintLab\n"+CHECK
    return B.L.once(B.harness(), B.SCENE, wrapped)+MAIN


def texts(old):
    verify(old/"stage.inc", B.STAGE_SHA)
    return {"fast217_fixture.inc": B.fixture(), "stage.inc": B.instrument((old/"stage.inc").read_text()),
            "surface.cpp": host(), "cpu.cpp": B.harness(cpu=True)}


def static_files(old, orchard, rows, manifest_path, manifest_pin):
    files = {"manifest.json": (manifest_path, manifest_pin), "lab.inc": (old/"lab.inc", B.LAB_SHA)}
    for k in NETS:
        path = k+".spv"
        files[path] = old/path, orchard["generated"][path]
    for row in rows:
        stem = "methods/"+row["name"]+"/"
        files[stem+"v.comp"] = row["source"], row["source_sha256"]
        for k, h in orchard["binaries"].items():
            folder = row["directory"] if k in R.PAIR else rows[0]["directory"]
            files[stem+k] = Path(folder)/k, row["spv_sha256"].get(k, h)
    return files


def staged(tmp, files, code):
    expect = {k: h for k, (_, h) in files.items()}
    expect.update({k: sha256(text.encode()).hexdigest() for k, text in code.items()})
    actual = {str(p.relative_to(tmp)): digest(p) for p in tmp.rglob("*")
              if p.is_file() and (p.suffix in (".inc", ".cpp", ".comp", ".spv") or p.name == "manifest.json")}
    require(actual == expect, "staged source, method or SPV changed")
    return expect


def inspect_inputs(stream):
    """Bind every archived frame signature to its original contiguous game planes."""
    h = sha256()
    inputs = {}
    for k in B.ARMS:
        inputs[k] = []
        for i in range(B.offset(k)+B.POST):
            tags = []
            for _ in range(3):
                data = stream.read(B.W*B.H*4)
                require(len(data) == B.W*B.H*4, f"truncated input at {k} {i}")
                h.update(data)
                tags.append(sha256(data).hexdigest())
            inputs[k].append(tags)
    require(not stream.read(1), "trailing input bytes")
    B.check_matches(inputs)
    return dict(input_sha256=h.hexdigest(), inputs=inputs)


def prepare(old, path, pin, tmp):
    old, tmp = Path(old).resolve(), Path(tmp).resolve()
    require(not tmp.is_relative_to(R.ROOT) and not tmp.is_relative_to(old), "separate scratch directory")
    doc = checked_manifest(path, pin)
    for row in doc["methods"]:
        require(not tmp.is_relative_to(row["directory"]), "output inside method")
    pins = sources()
    orchard = R.archived()[0]
    inputs = static_files(old, orchard, doc["methods"], path, pin)
    code = texts(old)
    tmp.mkdir(parents=True, exist_ok=False)
    for k, (src, h) in inputs.items():
        (tmp/k).parent.mkdir(parents=True, exist_ok=True)
        R.copy(src, tmp/k, h)
    for k, text in code.items():
        with (tmp/k).open("x") as out:
            out.write(text)
    generated = staged(tmp, inputs, code)
    compiler = os.environ.get("CXX", "g++")
    R.invoke(compiler, "-std=c++20", "-O2", tmp/"cpu.cpp", "-o", tmp/"cpu")
    R.invoke(compiler, "-std=c++20", "-O1", "-pthread", "-I"+str(R.CORE), "-I"+str(tmp),
             "-Itests", "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
             tmp/"surface.cpp", R.CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    R.invoke(tmp/"cpu", tmp/"inputs.bin")
    with (tmp/"inputs.bin").open("rb") as stream:
        exact = B.verify_inputs(stream)
        stream.seek(0)
        game = inspect_inputs(stream)
    require(json.loads(json.dumps(exact)) == game["inputs"], "input digest mismatch")
    require(pins == sources() and generated == staged(tmp, inputs, code), "changed during preparation")
    cfg = dict(**doc, **counts(len(doc["methods"])), **game, manifest_sha256=pin,
               device=orchard["device"], orchard=str(old), generated=generated, sources=pins,
               compiler=R.invoke(compiler, "--version").splitlines()[0],
               host=digest(tmp/"surface"), cpu=digest(tmp/"cpu"))
    return write(tmp/"prepared.json", cfg)


def inspect(tmp, prepared_pin):
    tmp = Path(tmp).resolve()
    verify(tmp/"prepared.json", prepared_pin)
    cfg = read(tmp/"prepared.json")
    verify(tmp/"surface", cfg["host"])
    verify(tmp/"cpu", cfg["cpu"])
    old = Path(cfg["orchard"])
    orchard = R.archived()[0]
    doc = checked_manifest(tmp/"manifest.json", cfg["manifest_sha256"])
    files = static_files(old, orchard, doc["methods"], tmp/"manifest.json", cfg["manifest_sha256"])
    with (tmp/"inputs.bin").open("rb") as stream:
        game = inspect_inputs(stream)
    checks = dict(**doc, **counts(len(doc["methods"])), **game, device=orchard["device"],
                  generated=staged(tmp, files, texts(old)), sources=sources())
    for k, value in checks.items():
        require(cfg[k] == value, "prepared mismatch "+k)
    B.check_matches(cfg["inputs"])
    return cfg


def decode(stream, names):
    """Read one whole method at a time. Length and the negative control are mandatory."""
    for name in names:
        arrays = {}
        for arm in B.ARMS:
            length = B.offset(arm)+B.POST
            size = length*B.H*B.W*3
            raw = stream.read(size)
            require(len(raw) == size, f"truncated {name} {arm}")
            arrays[arm] = np.frombuffer(raw, dtype=np.uint8).reshape(length, B.H, B.W, 3)
        require(np.array_equal(arrays["a"], arrays["repeat_a"]), f"repeat RGB mismatch {name}")
        yield name, arrays
    require(not stream.read(1), "trailing output bytes")


def blocks(path, names):
    names = tuple(names)
    require(len(set(names)) == len(names) and names, "duplicate or empty names")
    path = Path(path)
    require(path.stat().st_size == counts(len(names))["bytes_per_method"]*len(names), "output byte count")
    with path.open("rb") as stream:
        yield from decode(stream, names)


def validate_log(log, device, names):
    lines = log.splitlines()
    require(lines and lines[0] == device, "unexpected device")
    require(not re.search(r"Validation Error|SYNC-HAZARD|VUID-|\bERROR\b", log), "Vulkan error")
    require(len(lines) > 1 and re.fullmatch(
        r"maintenance4=1 storageExtendedFormats=[01] storageReadWithoutFormat=[01] storageWriteWithoutFormat=1",
        lines[1]), "Vulkan features")
    output = [f"CUTARM {name} {arm} {n} {n+1}" for name in names
              for arm, n in counts(1)["lengths"].items()]
    c = counts(len(names))
    output.append(f"CUTDONE {len(names)*c['frames_per_method']} {len(names)*c['calls_per_method']}")
    require(lines[2:] == output, "method, arm, frame or call order")


def files(tmp, net, cfg):
    names = [x["name"] for x in cfg["methods"]]
    path, log = tmp/(net+".bin"), tmp/(net+".txt")
    validate_log(log.read_text(), cfg["device"], names)
    hashes = {name: {arm: sha256(a).hexdigest() for arm, a in rows.items()}
              for name, rows in blocks(path, names)}
    return dict(log=digest(log), trace=digest(path), arms=hashes)


def capture(tmp, prepared_pin):
    tmp = Path(tmp).resolve()
    cfg = inspect(tmp, prepared_pin)
    require(not any((tmp/k).exists() or (tmp/k).is_symlink() for k in
                    ["record.json"]+[n+s for n in NETS for s in (".bin", ".txt")]), "existing outputs")
    folders = [tmp/"methods"/row["name"] for row in cfg["methods"]]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NR_IL_", "NR_RDX_", "NR_RENODX_")) and k != "SADE_HUE_TEST"}
    env.update(NR_RDX_DIRECT_READBACK="1", LP_NUM_THREADS="1")
    result = {}
    for net in NETS:
        log = R.invoke(tmp/"surface", tmp/(net+".spv"), tmp/"inputs.bin", tmp/(net+".bin"), *folders, env=env)
        with (tmp/(net+".txt")).open("x") as out:
            out.write(log)
        result[net] = files(tmp, net, cfg)
        require(inspect(tmp, prepared_pin) == cfg, "changed during capture")
        print(net, result[net]["trace"], flush=True)
    return write(tmp/"record.json", dict(**cfg, prepared_sha256=prepared_pin, files=result))


def verify_capture(root, prepared_pin):
    root = Path(root).resolve()
    cfg = inspect(root, prepared_pin)
    outputs = {net: files(root, net, cfg) for net in NETS}
    require(read(root/"record.json") == dict(**cfg, prepared_sha256=prepared_pin, files=outputs),
            "capture record mismatch")
    return digest(root/"record.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("manifest")
    p.add_argument("path", type=Path)
    p.add_argument("choice", metavar="NAME[=DIRECTORY]")
    p.add_argument("--source", type=Path)
    p = sub.add_parser("prepare")
    for key in ("orchard", "path", "manifest_sha", "root"):
        p.add_argument(key)
    for cmd in ("inspect", "run", "verify"):
        p = sub.add_parser(cmd)
        p.add_argument("root")
        p.add_argument("prepared_sha")
        if cmd == "verify":
            p.add_argument("--record-sha")
    args = ap.parse_args()
    if args.cmd == "manifest":
        result = write(args.path, manifest(args.choice, args.source))
    elif args.cmd == "prepare":
        result = prepare(args.orchard, args.path, args.manifest_sha, args.root)
    elif args.cmd == "inspect":
        inspect(args.root, args.prepared_sha)
        result = args.prepared_sha
    elif args.cmd == "run":
        result = capture(args.root, args.prepared_sha)
    else:
        result = verify_capture(args.root, args.prepared_sha)
        if args.record_sha is not None:
            require(result == args.record_sha, "record SHA-256 mismatch")
    print(result)


if __name__ == "__main__":
    main()
