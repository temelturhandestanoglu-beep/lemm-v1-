#!/usr/bin/env python3
"""Independent replay of R9 full Windows job log. No GPU or game execution."""
import argparse,base64,gzip,hashlib,importlib.util,json
from pathlib import Path

PART_BLOBS=["2f4f620a3b73461e93c234e39f0dbc5a9c6397d7","5ce515b00a59f80fe5712d85d36e156c4bc58556","8938f2c61563b4adb80026919e79fd648c331250","18e543d916518ce7ea75db5e93b95eb59dab2b4b","a83a01f181625688d4ac3324f41ae31e5bd4d91a","00cf95ae679e3024189fb54ae7850d6b10292dcd","e86c728da05eca324892f0a8e21210f0b0cb7c4f"]
ORACLE_BLOBS={
"sources/ci/backbuffer-r9/verify.py":"6c6079451a325d83dfe28356c8ab8bc10a378138",
"sources/ci/lifecycle-churn/verify.py":"bb8b3ce0fc0ef2f9d2ddfae4a2cd47de332722ba"}
EXPECTED={
"build.json","smoke.json","smoke.jsonl","smoke.stderr.log","smoke.exit","smoke-verification.json",
"soak.json","soak.jsonl","soak.stderr.log","soak.exit","soak-verification.json",
"bad-interior.exit","bad-interior.json","bad-interior.stderr.log"}
def git_blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def sha(b):return hashlib.sha256(b).hexdigest()
def require(v,why):
    if not v:raise ValueError(why)
def replay(root,out=None):
    parts=sorted((root/"job-log").glob("part-*.txt"))
    require([p.name for p in parts]==[f"part-{i:03d}.txt" for i in range(1,len(PART_BLOBS)+1)],"all job log parts")
    for p,expected in zip(parts,PART_BLOBS):
        require(git_blob(p.read_bytes())==expected,"Git blob mismatch "+p.name)
    raw_log=b"".join(p.read_bytes() for p in parts)
    text=raw_log.decode("utf-8")
    meta={}; chunks={}; ended=set(); all_count=None
    for line in text.splitlines():
        if " EVIDENCE_FILE " in line:
            record=json.loads(line.split(" EVIDENCE_FILE ",1)[1]);name=record["name"]
            require(name in EXPECTED and name not in meta,"duplicate or unexpected evidence")
            meta[name]=record;chunks[name]={}
        elif " EVIDENCE_CHUNK " in line:
            name,index,data=line.split(" EVIDENCE_CHUNK ",1)[1].split(" ",2);index=int(index)
            require(name in chunks and name not in ended and index not in chunks[name],"unexpected chunk")
            chunks[name][index]=data
        elif " EVIDENCE_END " in line:
            name=line.split(" EVIDENCE_END ",1)[1].strip()
            require(name in chunks and name not in ended,"duplicate end");ended.add(name)
        elif " EVIDENCE_ALL_VERIFIED " in line:
            all_count=int(line.split(" EVIDENCE_ALL_VERIFIED ",1)[1])
    require(set(meta)==EXPECTED and ended==EXPECTED and all_count==14,"missing exported evidence")
    recovered={}
    for name in sorted(EXPECTED):
        m=meta[name];units=chunks[name]
        require(set(units)==set(range(m["chunks"])),"missing numbered chunk "+name)
        packed=base64.b64decode("".join(units[i] for i in range(m["chunks"])),validate=True)
        require(len(packed)==m["gzipSize"] and sha(packed)==m["gzipSha256"],"packed hash "+name)
        data=gzip.decompress(packed)
        require(len(data)==m["size"] and sha(data)==m["sha256"],"raw hash "+name)
        recovered[name]=data
    require(recovered["bad-interior.exit"]==b"17","negative pixel test did not fail")
    require(b"FULL_FRAME_MISMATCH" in recovered["bad-interior.stderr.log"],"missing pixel comparator rejection")
    for path,blob in ORACLE_BLOBS.items():
        require(git_blob((root/path).read_bytes())==blob,"unverified oracle "+path)
    filename=root/"sources/ci/backbuffer-r9/verify.py"
    spec=importlib.util.spec_from_file_location("lemmylevni_r9_offline_verifier",filename)
    oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(oracle)
    oracle.selftest()
    results={}
    for mode in ("smoke","soak"):
        require(recovered[mode+".exit"]==b"0","child nonzero "+mode)
        s=json.loads(recovered[mode+".json"])
        events=[json.loads(row) for row in recovered[mode+".jsonl"].splitlines()]
        proof=oracle.validate(s,events)
        original=json.loads(recovered[mode+"-verification.json"].decode("utf-8-sig"))
        require(original["passed"] is True and original["events_sha256"]==sha(recovered[mode+".jsonl"]),
                "CI verifier content or hash mismatch")
        for key in ("cycles","presents","backbufferPixels","verifiedPixels","r7LifecycleEvents","r9Events"):
            require(original[key]==proof[key],"CI verifier differs "+key)
        require(proof["backbufferPixels"]==proof["presents"] and proof["verifiedPixels"]>proof["presents"],"unproven full RGBA readback")
        results[mode]=proof
    build=json.loads(recovered["build.json"])
    require(build["sha"]=="a64f3a2b02c5c2d4dcf65b62b7e8ad0ebc4cd10f" and
            build["run"]=="44920115872" and
            build["production"]=="0682aaf702b94386e37fbe94720b37cd69c7f7ad" and
            build["cppSha256"]=="056ae69a5940a27754105ffecbbae3e1ed65bfe2c8c4d87025bc9163cd71e548" and
            build["exeSha256"]=="e7ed3b7e4c92026e5637a887ae122052db50c0cec2da1ac1369ab668865bb95e" and
            build["privateHost"] is False and build["physicalGpu"] is False and build["actualGame"] is False,
            "build provenance")
    if out:
        require(not out.exists() or not list(out.iterdir()),"output must be empty")
        out.mkdir(parents=True,exist_ok=True)
        for name,content in recovered.items():(out/name).write_bytes(content)
    return {"passed":True,"log_bytes":len(raw_log),"log_sha256":sha(raw_log),
            "source_blob_parts":len(parts),"recovered_files":len(recovered),
            "recovered_bytes":sum(map(len,recovered.values())),"smoke":results["smoke"],"soak":results["soak"],
            "windows_rerun":False,"private_gpu_accepted":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path);a=p.parse_args()
    print(json.dumps(replay(Path(__file__).resolve().parent,a.out),sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("REPLAY_FAILED",repr(exc));raise SystemExit(17)
