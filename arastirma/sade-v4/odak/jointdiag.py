"""Sabit çapraz sahnede önceki merkezin etkisini iki yazılımsal Vulkan koşusuyla ayır."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
from attribution import replace
import diacheck
from diagonal import NAMES
from series import groups
from summary import D, E, read, sha

GEN, SERIES = groups["jointfit"]
NEW = SERIES.split()
CONTROLS = NAMES[:4]
CURRENT = CONTROLS + NEW
LINE = "    if (slow && speed<.25) v4_change=v4_abs(here-before[0]);\n"
PIN = "6cad77a065b36c963f71342c44257642e0a263ba"
PINS = {
    "diagonal.py": "303f8de50dd5fbf409f50d78414668ade22be37f719559f91624403862afa1ba",
    "diagonal.cpp": "5b8fd582ad35488b5ffe056ec6b3ec0e976dc20d3397efee7a6d73e2d71b719a",
    "diacheck.py": "03873f73586b658cde4c3e23289c3b538ac17beee28f2ebc0c9200f2e4f40247",
    "jointshader.py": "e675eddc3477906e95d6f1404ffaf5cd0319284807835837a6a0e25378880fc3",
    "evidence/jointweights.json": "bf09a72015ce65e302d84eb915804d0e9367fd4bd81f390e64257db2ac5a12c5",
}
DUMP = r"""
            static int callIndex = 0;
            const auto id = std::to_string(kind)+"-"+std::to_string(callIndex++ % 16);
            std::ofstream dst(std::string(std::getenv("ODAK_RGB"))+"/"+id, std::ios::binary);
            for(const auto& rgb : a.rgb)
                dst.write(reinterpret_cast<const char*>(rgb.data()),rgb.size());
            require(dst.good(),"RGB readback failed");
"""


def sources():
    assert GEN == "jointshader" and NEW == ["plane", "facet", "rivet", "relief"]
    assert all(sha(D/name) == digest for name,digest in PINS.items())
    return {p:sha(D/p) for p in (*PINS, "jointdiag.py", "evidence/diagonal.json", "evidence/cost-jointfit.json")}


def render(tmp, v3, disabled):
    tmp.mkdir()
    cpp = '#include <fstream>\n' + (D/"diagonal.cpp").read_text()
    cpp = replace(cpp, "            return a;", DUMP+"            return a;")
    (tmp/"observer.cpp").write_text(cpp)
    def prepare(src, name):
        if disabled and name in NEW:
            original = src.read_text()
            changed = replace(original, LINE, "")
            assert "float v4_change=-1.;" in changed
            src.write_text(changed)
        return sha(src)
    def rgb_path(net):
        dest = tmp/net
        dest.mkdir()
        return str(dest)

    text = (D/"diagonal.py").read_text()
    text = replace(text, "'joint','radial','collar','rebuild'", ",".join(map(repr, NEW)))
    text = replace(text, "('grad','opening')", "('grad','opening','joint')")
    text = replace(text, ".get(name,'opening')", ".get(name,'jointfit')")
    text = replace(text, "D/'diagonal.cpp',core/", "tmp/'observer.cpp',core/")
    text = replace(text, "result['shaders'][name]=expected", "result['shaders'][name]=prepare(src,name)")
    text = replace(text, "        proc=subprocess.run(", "        env['ODAK_RGB']=rgb_path(net)\n        proc=subprocess.run(")
    ns = dict(__name__="paired", __file__=str(D/"diagonal.py"), prepare=prepare, rgb_path=rgb_path)
    exec(compile(text, ns["__file__"], "exec"), ns)
    assert ns["NAMES"] == CURRENT
    out = ns["run"](tmp, v3)
    out["observer"] = sha(tmp/"observer.cpp")
    return out


def clips(tmp):
    output = {}
    for net in ("base","alt"):
        for k in range(4):
            for i,name in enumerate(CURRENT):
                for mate,kind in enumerate(("object","empty")):
                    key = f"{net}/{k}/{name}/{kind}"
                    a,b = [(tmp/mode/net/f"{k}-{2*i+mate}").read_bytes()
                           for mode in ("original","disabled")]
                    assert len(a) == len(b) == 384*216*3*12
                    if name in CONTROLS + ["plane"] or kind == "empty":
                        assert a == b, key
                    output[key] = [hashlib.sha256(z).hexdigest() for z in (a,b)]
    return output


def verify(data):
    assert data["inputs"] == sources() and data["commit"] == PIN and data["removed"] == LINE
    previous = read("diagonal")
    fixed = diacheck.check()
    first, second = data, data["disabled"]
    assert first["observer"] == second["observer"]
    assert first["shaders"] == data["original_hashes"]
    assert len(data["clips"]) == 128
    summaries = []
    for d in (first, second):
        assert d["frames"] == previous["frames"] == 1536
        assert d["sources"] == previous["sources"]
        for net in ("base","alt"):
            assert d["programs"][net] == previous["programs"][net]
            for k in map(str,range(4)):
                rows = d["samples"][net][k]
                assert list(rows) == CURRENT
                for name in CONTROLS:
                    assert rows[name] == previous["samples"][net][k][name]
                    assert d["programs"][name] == previous["programs"][name]
                    assert d["shaders"][name] == previous["shaders"][name]
                assert rows["plane"] == first["samples"][net][k]["plane"]
                for name in CURRENT:
                    for mate in ("object","empty"):
                        a,b = data["clips"][f"{net}/{k}/{name}/{mate}"]
                        if name in CONTROLS+["plane"] or mate == "empty":
                            assert a == b
        def lookup(label):
            if label == "diagonal":
                return d
            obj = read(label)
            if d is second and label == "cost-jointfit":
                for name in NEW:
                    assert obj[name]["source"] == first["shaders"][name]
                    assert first["shaders"][name] != second["shaders"][name]
                    obj[name]["source"] = second["shaders"][name]
            return obj
        code = replace((D/"diacheck.py").read_text(), ".get(name,'opening')", ".get(name,'jointfit')")
        ns = dict(__name__="score", __file__=str(D/"diacheck.py"))
        exec(compile(code, ns["__file__"], "exec"), ns)
        ns.update(NAMES=CURRENT, read=lookup)
        score = ns["check"]()
        assert all(score[name] == fixed[name] for name in CONTROLS)
        summaries.append(score)
    assert summaries[0]["plane"] == summaries[1]["plane"]
    return summaries


def run(tmp, v3):
    pins = sources()
    print("Özgün hesap", flush=True)
    first = render(tmp/"original", v3, False)
    print("Önceki merkez işareti kapalı", flush=True)
    second = render(tmp/"disabled", v3, True)
    for name in NEW:
        key = name+"_clean.comp"
        org = (tmp/"original"/key).read_text()
        assert replace(org, LINE, "") == (tmp/"disabled"/key).read_text()
    first.update(commit=PIN, inputs=pins, removed=LINE, disabled=second,
                 original_hashes=first["shaders"].copy(), clips=clips(tmp))
    verify(first)
    (E/"diagonal_jointfit.json").write_text(json.dumps(first, indent=1, allow_nan=False)+"\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Denetimler için Python -O kullanmayın")
    if len(sys.argv) == 2:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp), Path(sys.argv[1]).resolve())
    for i,summary in enumerate(verify(read("diagonal_jointfit"))):
        print("Özgün" if i == 0 else "İşaret kapalı")
        for name,row in summary.items():
            print(name, *[k+"=%.7g/%d"%(row[k]["value"],len(row[k]["losses"])) for k in
                   ("trail","first","fluctuation","uncovered","stopped","new","v3_stable_peak")])
