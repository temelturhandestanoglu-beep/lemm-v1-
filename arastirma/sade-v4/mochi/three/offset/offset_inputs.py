"""Cross-check the two C++ input loops and independent byte-level Python geometry."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

from build_offset import D, b, COUNT, N, FRAME

BUILD=json.loads((D/"build.json").read_text())
CLOCK=(0,0,1,2,3,4,5,6,7)
SCENES=("stripe","bare")


def planes(scene,k):
    b.check(scene in SCENES and 0<=k<8, "bad input index")
    # Independent tiling of the unoccluded 32x32 pattern.
    rgba=bytearray(b"".join(b"".join(bytes((32+x,32+y,32+(x^y),255)) for x in range(32))*10
                            for y in range(32))*10)
    mv=bytearray(FRAME)
    if scene=="stripe":
        mark=bytes((240,190,100,255))*24
        flow=struct.pack("<ee",-8. if k else 0.,0.)*24
        for y in range(21,300):
            start=(y*N+32+8*k)*4
            rgba[start:start+96]=mark
            mv[start:start+96]=flow
    return bytes(rgba),bytes(mv)


def consume(stream,scene,clock):
    digest=sha256()
    records=[]
    for k in clock:
        item=[]
        for wanted in planes(scene,k):
            got=stream.read(FRAME)
            b.check(len(got)==FRAME and got==wanted,"unexpected input colour or motion")
            item.append(sha256(got).hexdigest())
            digest.update(got)
        records.append(item)
    return {"frames":records, "trace":digest.hexdigest()}


def reference(lab):
    root=lab/"offset41"
    exe=root/"check_inputs"
    b.check(not exe.is_symlink() and b.sha(exe)==BUILD["products"]["check_inputs"],"CPU checker SHA")
    raw={}
    # This executable contains just the two byte generators and standard C++ headers.
    with subprocess.Popen([exe],stdout=subprocess.PIPE) as process:
        for scene in SCENES:
            base=consume(process.stdout,scene,range(8))
            delayed=consume(process.stdout,scene,CLOCK)
            b.check(delayed["frames"][1:]==base["frames"] and delayed["frames"][0]==base["frames"][0],
                    "offset cross-check")
            raw[scene]={"original":base,"offset":delayed}
        b.check(not process.stdout.read(1) and process.wait()==0,"CPU input checker")
    return {"clock":list(CLOCK),"format":["RGBA8","RG16F-LE"],"side":N,"scenes":raw,
            "cpu_inputs":b.sha(exe),"script":b.sha(Path(__file__))}


def validate(path,scene,ref):
    b.check(path.is_file() and not path.is_symlink() and path.stat().st_size==COUNT*2*FRAME,"trace size")
    with path.open("rb") as f:
        result=consume(f,scene,CLOCK)
        b.check(not f.read(1),"trailing input")
    b.check(result==ref["scenes"][scene]["offset"],"trace does not match CPU proof")
    return result["trace"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    result=reference(args.lab.resolve(strict=True))
    dest=D/"inputs.json"
    if args.write:
        with dest.open("x") as f:
            json.dump(result,f,indent=1,sort_keys=True)
            f.write("\n")
    b.check(json.loads(dest.read_text())==result,"replay changed")
    print({s:result["scenes"][s]["offset"]["trace"] for s in SCENES})
