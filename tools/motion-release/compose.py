"""Compose the optional E4 build in CI only. The ordinary H1 core has no E4 hooks."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

REFERENCE = "93a482092afdccdf755eb90e1071276b0b96eb03"
E4 = "9e646f829d9e07571339341cbda979b306fd0c4f"
BRIDGE = "OptiScaler/with_dx12/dx11_with_dx12_sc.cpp"
SHARED = {BRIDGE, "OptiScaler/dlssnr/DlssNr_Menu.cpp", "OptiScaler/dlssnr/amd/PresentExperimental.h"}
ONLY_E4 = {"OptiScaler/hooks/FG_Hooks.cpp", "OptiScaler/latency/Menu.h", "OptiScaler/latency/Trace.h",
           "OptiScaler/latency/Present.h"}

def git(*args):
    return subprocess.check_output(["git", *args])

def combine(path, source, original, e4):
    if path == BRIDGE:
        # This call gained a final argument in H1, immediately before E4's event 18.
        old = b"settings, &guides, neural, true, terminal);"
        new = b"settings, &guides, neural, true, terminal, motionRequest);"
        assert original.count(old) == e4.count(old) == source.count(new) == 1
        original, e4 = original.replace(old,new), e4.replace(old,new)
    with TemporaryDirectory() as d:
        paths = [Path(d)/str(i) for i in range(3)]
        for file, data in zip(paths,[source,original,e4]):
            file.write_bytes(data)
        merged = git("merge-file","-p",*map(str,paths))
    assert merged.count(b"LemmyTrace::") == e4.count(b"LemmyTrace::")
    assert merged.count(b"LemmyMotion::") == source.count(b"LemmyMotion::")
    return merged

if __name__ == "__main__":
    files = set(git("diff","--name-only",REFERENCE,E4,"--","OptiScaler").decode().splitlines())
    assert files == ONLY_E4 | SHARED
    locked = {r.split(" ",1)[1] for r in Path("tests/lemmylevni2/fg-korunan.txt").read_text().splitlines()
              if r and not r.startswith("#")}
    assert not files.intersection(locked)
    for name in sorted(files):
        src = Path(name)
        data = git("show",E4+":"+name)
        if name in SHARED:
            data = combine(name,git("show","HEAD:"+name),git("show",REFERENCE+":"+name),data)
        else:
            assert not git("diff","--name-only",REFERENCE,"HEAD","--",name)
        src.parent.mkdir(parents=True,exist_ok=True)
        src.write_bytes(data)
        print("H1+E4:",name)
