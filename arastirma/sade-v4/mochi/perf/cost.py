"""Static SPIR-V inspection. Transient analysis modules stay in memory."""
import argparse
from array import array
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

D = Path(__file__).resolve().parent
M = D.parent
sys.path.insert(0, str(M))
import build as b

HASH = lambda data: hashlib.sha256(data).hexdigest()
check = b.check
OPT = ["--freeze-spec-const", "--fold-spec-const-op-composite", "--eliminate-dead-branches",
       "--eliminate-dead-functions", "--eliminate-dead-code-aggressive",
       "--eliminate-dead-functions", "--strip-debug", "--compact-ids"]
# The unmodified pipelines are counted after step specialisation and removal of dead functions.
# In the counterfactual display slices, inline helpers and fold the chosen push fields as well.
SLICE = ["--merge-return", "--inline-entry-points-exhaustive", "--private-to-local",
         "--eliminate-local-single-block", "--eliminate-local-single-store", "--ssa-rewrite",
         "--ccp", "--simplify-instructions", "--eliminate-dead-branches", "--eliminate-dead-code-aggressive",
         "--merge-blocks", "--ccp", "--simplify-instructions", "--eliminate-dead-branches",
         "--eliminate-dead-code-aggressive", "--eliminate-dead-functions", "--compact-ids"]
CODES = {12:"ExtInst", 57:"FunctionCall", 95:"ImageFetch", 98:"ImageRead", 99:"ImageWrite",
         127:"FNegate", 129:"FAdd", 131:"FSub", 133:"FMul", 136:"FDiv", 142:"VectorTimesScalar",
         148:"Dot", 169:"Select", 224:"ControlBarrier", 225:"MemoryBarrier", 241:"AtomicOr",
         246:"LoopMerge", 250:"BranchConditional"}
FLOAT = (127,129,131,133,136,142,148)
MEMBERS = {4:32,5:36,6:40,7:44,13:76}
NORMAL = (1<<28) | 4096 | 8192 | 64 | 65536
RESET = 1<<28
PINS = {"nr_renodx.cpp":"76901f318587b1c09249b25760cd054b3e9e83134543ac9a65974a5f477e8594",
        "nr_renodx.hpp":"fad2c1ab5b05b7d56229c1117b60451cf1f8e1aa150e2cb392b9e2db4d00e29d"}


def words(data):
    check(sys.byteorder == "little" and len(data)%4==0 and len(data)>=20, "SPIR-V size or byte order")
    w = array("I", data)
    check(w[0] == 0x07230203 and w.itemsize == 4 and w[4] == 0, "SPIR-V header")
    return w


def walk(w):
    i = 5
    while i < len(w):
        op = w[i] & 65535
        n = w[i] >> 16
        check(n > 0 and i+n <= len(w), "bad instruction length")
        yield i, op, w[i+1:i+n]
        i += n


def push_values(power, slot, reset):
    check(power in (1,2,3) and slot in (0,1) and isinstance(reset,bool), "unsupported branch")
    delta = struct.unpack("<I", struct.pack("<f", power - 2))[0]
    return {4:1,5:slot,6:2,7:RESET if reset else NORMAL,13:delta}


def specialize(data, values):
    """Only replace direct scalar loads from checked Push members by typed OpCopyObject."""
    w = words(data)
    pointers, offsets, constants, chains, types, specs = {}, {}, {}, {}, {}, {}
    loads = []
    pc = start = None
    for i,op,a in walk(w):
        if op == 16:
            if a[1] == 17:
                check(list(a[2:]) == [16,16,1], "unexpected local size")
        elif op in (21,22):
            types[a[0]] = [op,*a[1:]]
        elif op == 32 and a[1] == 9:  # PushConstant
            pointers[a[0]] = a[2]
        elif op == 72 and a[2] == 35:  # Offset
            offsets[a[0],a[1]] = a[3]
        elif op == 71 and a[1] == 1:
            specs[a[2]] = a[0]
        elif op == 43 and len(a)==3:
            constants[a[1]] = a[2]
        elif op == 54 and start is None:
            start = i
        elif op == 59 and a[2] == 9:
            check(pc is None, "multiple push blocks")
            pc, structure = a[1], pointers[a[0]]
        elif op == 65 and a[2] == pc:
            member = constants[a[3]]
            if member in values:
                check(len(a)==4 and offsets[structure,member] == MEMBERS[member], "wrong member offset")
                chains[a[1]] = (member,pointers[a[0]])
        elif op == 61 and a[2] in chains:
            member, ty = chains[a[2]]
            check(len(a)==3 and a[0]==ty and types[ty] == ([22,32] if member==13 else [21,32,0]),
                  "wrong push load type")
            loads.append((i,member,ty))
    check(start and set(specs)=={0,1} and {5,6,7} <= {m for _,m,_ in loads}, "unexpected shader interface")
    new, ids = array("I"), {}
    for i,key,ty in loads:
        if key not in ids:
            ids[key] = w[3]
            w[3] += 1
            new.extend([4<<16|43,ty,ids[key],values[key]])  # OpConstant
        w[i] = 4<<16|83
        w[i+3] = ids[key]
    w[start:start] = new
    return w.tobytes()


def cost(data):
    w = words(data)
    counts, shared_types, shared_ptrs = Counter(), set(), set()
    shared_read = shared_write = 0
    for i,op,a in walk(w):
        counts[op] += 1
        if op==32 and a[1]==4:  # Workgroup pointer
            shared_types.add(a[0])
        elif op in (59,65,66,67,83) and a[0] in shared_types:
            shared_ptrs.add(a[1])
        elif op==61 and a[2] in shared_ptrs:
            shared_read += 1
        elif op==62 and a[0] in shared_ptrs:
            shared_write += 1
    stats = {"Op"+name:counts[op] for op,name in CODES.items()}
    stats.update(float_sites=sum(counts[k] for k in FLOAT), shared_load=shared_read, shared_store=shared_write)
    return stats


def analyse(data, mode, values=None, side=8):
    check(mode in (0,1,2,4,6) and side in (8,16) and (values is None or mode==1), "invalid profile")
    if values is not None:
        data = specialize(data, values)
    args = ["spirv-opt", "--target-env=vulkan1.3", "--set-spec-const-default-value",
            f"0:{mode} 1:{side}", *OPT, *(SLICE if values is not None else []), "-", "-o", "-"]
    folded = subprocess.run(args,input=data,stdout=subprocess.PIPE,check=True).stdout
    subprocess.run(["spirv-val","--target-env","vulkan1.3","-"],input=folded,check=True)
    return cost(folded)


def read(path):
    return json.loads(path.read_text())


def inventory(lab):
    """Pair identity and prior whole-module counts are carried forward from their own records."""
    extra = read(M / "pairs41.json")
    one = read(M / "one/build.json")["shaders"]
    two = read(M / "two/shader.json")["generated"]
    three = read(M / "three/build.json")["modes"]
    out = {}
    for name in (*b.PAIRS, *extra):
        if name in b.PAIRS:
            folder = lab/"build/renodx"/name
            pins = dict(zip(b.PAIR, b.PAIRS[name][1:]))
            strength = [1,2,3] if name=="v3" else [3]
        else:
            folder = lab / extra[name]["path"]
            pins = extra[name]["bindings"]
            strength = [int(extra[name]["strength"])]
        check(set(pins) == set(b.PAIR) and folder.resolve().is_relative_to(lab), "unknown pair")
        earlier = one.get(name) or two.get(name) or three.get(name,{}).get("hash")
        for key, pin in pins.items():
            check(not (folder/key).is_symlink() and b.sha(folder/key) == pin, "changed shader "+name)
            if earlier:
                check(earlier[key] == pin, "changed build evidence")
        old = three.get(name,{}).get("static")
        if old:
            check(set(old)==set(pins), "old census coverage")
        out[name] = (folder,pins,strength,old)
    return out


def difference(row, control):
    check(row.keys()==control.keys(), "metric mismatch")
    return {key:value-control[key] for key,value in row.items() if value!=control[key]}


def schedule(reset, slot=None):
    """Calls of the Sade pair only. Other stages and central graph are separate."""
    if reset:
        return [(0,0),(1,0),(0,1),(1,1)]
    check(slot in (0,1),"missing slot")
    return [(mode,slot) for mode in (0,6,4,2,1)]


def profile(data, power):
    result = {}
    for reset in (False, True):
        for slot in (0,1):
            key = ("reset" if reset else "ordinary")+str(slot)
            row = analyse(data,1,push_values(power,slot,reset))
            check(row["OpFunctionCall"] == 0, "incomplete inlining")
            result[key] = row
    return result


def calculate(lab):
    path = lab/"large/build"
    for name,pin in PINS.items():
        check(b.sha(path/"core"/name) == b.sha(b.CORE/name) == pin,"host source mismatch")
    check(b.sha(path/"trained.cpp") == read(M/"batch/build.json")["inputs"]["trained.cpp"],"trained source")
    sources = {key:b.sha(M/key) for key in ("build.py","pairs41.json","one/build.json",
               "two/shader.json","three/build.json","batch/build.json","perf/cost.py")}
    tools = {k:b.sha(Path(shutil.which(k)).resolve()) for k in ("spirv-opt","spirv-val")}
    info = inventory(lab)
    rows = {}
    for name,(folder,pins,powers,old) in info.items():
        print(name, flush=True)
        raw = (folder/b.PAIR[0]).read_bytes()
        check(HASH(raw)==pins[b.PAIR[0]], "changed raw")
        # The pair's graded variant is pinned only. The examined host does not select it.
        pipeline = {str(mode):analyse(raw,mode) for mode in (0,1,2,4,6)}
        pipeline["2wide"] = analyse(raw,2,side=16)
        display = {str(p):profile(raw,p) for p in powers}
        d = rows[name] = dict(sha256=pins,bytes=len(raw),pipelines=pipeline,display=display)
        if old:
            d["prior_module_sites"] = old[b.PAIR[0]]
        if name!="v3":
            control = rows["v3"]
            d["pipeline_delta"] = {key:difference(row,control["pipelines"][key])
                                     for key,row in pipeline.items()}
            d["display_delta"] = {p:{k:difference(row,control["display"][p][k])
                                      for k,row in group.items()} for p,group in display.items()}
    return dict(methods=rows,sources=sources,tools=tools,host=PINS,
                schedule={"reset":schedule(True), "ordinary0":schedule(False,0),"ordinary1":schedule(False,1)},
                modes={"1":dict(normal_flags=NORMAL,reset_flags=RESET),"side":8,"wide":16},
                optimization=OPT,additional_display_optimization=SLICE)


if __name__ == "__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("lab",type=Path)
    ap.add_argument("--write",action="store_true")
    opt=ap.parse_args()
    doc = calculate(opt.lab.resolve(strict=True))
    dest = D/"cost.json"
    encoded = json.dumps(doc,indent=1,sort_keys=True)+"\n"
    if opt.write:
        with dest.open("x") as f:
            f.write(encoded)
    check(dest.read_text()==encoded,"cost record mismatch")
    print("verified",len(doc["methods"]))
