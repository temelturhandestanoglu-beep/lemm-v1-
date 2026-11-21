#!/usr/bin/env python3
"""Independent offline re-evaluation of R10's exact Windows job log and native evidence.
This executes no Windows, private model, physical GPU or game."""
import argparse,base64,gzip,hashlib,importlib.util,json
from pathlib import Path
BASE=Path(__file__).resolve().parent
PART_BLOBS=[
 "2510742e4dddacad90d33298def73e83289a0a70",
 "5d57cd5b57081050d2798ddfa808e7076cd51914",
 "e5efe932d8cca617b26ee36c6697d813daedab59",
 "2989fafedbff2d5227d508cc3df7213d638d1633",
 "ac9043460f851e9928cd0510f0f3f17a9ff3ab7d",
 "7ae3a36158fb440e26375efce8d365fcb8e81e2e",
 "f3a8070872988218a49048d039f0219ba3fcf9c0",
 "0eab21047f75e9d0d279586bd8e077c9b968269a"
]
ORACLE_BLOBS={
 "sources/ci/backbuffer-r10/verify.py":"5f1edeab8cfff13e0a2a00f04f3729281e85f27d",
 "sources/ci/backbuffer-r9/verify.py":"6c6079451a325d83dfe28356c8ab8bc10a378138",
 "sources/ci/lifecycle-churn/verify.py":"bb8b3ce0fc0ef2f9d2ddfae4a2cd47de332722ba"
}
SOURCE_BLOBS={
 "sources/ci/backbuffer-r10/main.cpp":"77a0bfe1e5e8830a0df7b85637260e8e442b59b3",
 "sources/ci/backbuffer-r10/run-ci.ps1":"4b922cb984bbf626fe69ffcde7184b11ce1e4a8e",
 "sources/ci/backbuffer-r10/emit.py":"3c7e90a9e5d73a6d4262fb6f5d25bd47bbb64ef9",
 "sources/.github/workflows/lemmylevni-motion-scene-r10.yml":"a5157ea958e8dce9eff13b0410b2311acd8c3b01",
 "sources/ci/lifecycle-churn/lifecycle.cpp":"139ecc4e842af198ce5f3d34b91a2e046922529a"
}
EXPECTED={
 "build.json",
 "smoke.json","smoke.jsonl","smoke.stderr.log","smoke.exit","smoke-verification.json",
 "soak.json","soak.jsonl","soak.stderr.log","soak.exit","soak-verification.json",
 "bad-age.exit","bad-age.json","bad-age.stderr.log",
 "bad-ghost.exit","bad-ghost.json","bad-ghost.stderr.log"
}
LOG_BYTES=3024364
LOG_SHA256="437090473a307e8e7c9ea40f44cf0be6f2e78239fd4ac95e45c07b814057eecd"
def check(condition,why):
 if not condition:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode("ascii")+b"\0"+b).hexdigest()
def load():
 parts=sorted((BASE/"job-log").glob("part-*.txt"))
 check([p.name for p in parts]==[f"part-{i:03d}.txt" for i in range(1,9)],"missing/reordered job log part")
 for p,expected in zip(parts,PART_BLOBS):
  check(blob(p.read_bytes())==expected,"Git blob mismatch "+p.name)
 raw=b"".join(p.read_bytes() for p in parts)
 check(len(raw)==LOG_BYTES and sha(raw)==LOG_SHA256,"unaltered original job log")
 records={}; chunks={};ended=set(); reported=None
 for line in raw.decode("utf-8").splitlines():
  if " EVIDENCE_FILE " in line:
   m=json.loads(line.split(" EVIDENCE_FILE ",1)[1]);name=m["name"]
   check(name in EXPECTED and name not in records,"unexpected/duplicate evidence file")
   records[name]=m;chunks[name]={}
  elif " EVIDENCE_CHUNK " in line:
   name,idx,data=line.split(" EVIDENCE_CHUNK ",1)[1].split(" ",2)
   idx=int(idx)
   check(name in chunks and name not in ended and idx not in chunks[name],"unexpected/duplicate evidence chunk")
   chunks[name][idx]=data
  elif " EVIDENCE_END " in line:
   name=line.split(" EVIDENCE_END ",1)[1].strip()
   check(name in chunks and name not in ended,"missing or duplicate end")
   ended.add(name)
  elif " EVIDENCE_ALL_VERIFIED " in line:
   check(reported is None,"duplicate all-verified");reported=int(line.split(" EVIDENCE_ALL_VERIFIED ",1)[1])
 check(set(records)==EXPECTED and ended==EXPECTED and reported==len(EXPECTED),"incomplete exported evidence")
 result={}
 for name in sorted(EXPECTED):
  m=records[name]
  check(set(chunks[name])==set(range(m["chunks"])),"missing numbered chunk "+name)
  packed=base64.b64decode("".join(chunks[name][i] for i in range(m["chunks"])),validate=True)
  check(len(packed)==m["gzipSize"] and sha(packed)==m["gzipSha256"],"gzip digest "+name)
  plain=gzip.decompress(packed)
  check(len(plain)==m["size"] and sha(plain)==m["sha256"],"raw digest "+name)
  result[name]=plain
 return result
def replay(out=None):
 for path,expected in {**ORACLE_BLOBS,**SOURCE_BLOBS}.items():
  check(blob((BASE/path).read_bytes())==expected,"source changed "+path)
 files=load()
 for bad in ("bad-age","bad-ghost"):
  check(files[bad+".exit"]==b"17","negative native exit "+bad)
  check(b"SCENE_FRAME_MISMATCH" in files[bad+".stderr.log"],"missing native rejection "+bad)
  check(files[bad+".json"]==b"","negative JSON must be empty "+bad)
 build=json.loads(files["build.json"].decode("utf-8-sig"))
 check(build["run"]=="44930515630","Windows run ID")
 check(build["sha"]=="19ff771a646a32fce06ebd01cfd3dfc8acdea8d0","GitHub PR merge source")
 check(build["production"]=="0682aaf702b94386e37fbe94720b37cd69c7f7ad","production provenance")
 check(build["cppSha256"]=="e1af0d95c62b84fb0d62f5b4a2cf6767790aaf54312d7ba508994a94ba39e039","native source SHA256")
 check(build["exeSha256"]=="bbe444bc3d44002d2e17478c5ca9ba4a4032895be25d7ba60570d9095d25a07b","native EXE SHA256")
 check(build["privateHost"] is False and build["physicalGpu"] is False and build["actualGame"] is False,"prohibited product/host/GPU claim")
 path=BASE/"sources/ci/backbuffer-r10/verify.py"
 spec=importlib.util.spec_from_file_location("r10_frozen_oracle",path)
 oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(oracle)
 oracle.selftest()
 metrics={}
 for mode in ("smoke","soak"):
  check(files[mode+".exit"]==b"0","Windows child failed "+mode)
  summary=json.loads(files[mode+".json"].decode("utf-8-sig"))
  rows=[json.loads(x) for x in files[mode+".jsonl"].splitlines()]
  proof=oracle.validate(summary,rows)
  original=json.loads(files[mode+"-verification.json"].decode("utf-8-sig"))
  check(original.get("passed") is True and original.get("events_sha256")==sha(files[mode+".jsonl"]),
        "original CI oracle receipt "+mode)
  for key in ("cycles","presents","backbufferPixels","verifiedPixels","sceneFrames",
              "gpuUploadVerifiedPixels","r7LifecycleEvents","r9Events"):
   check(original.get(key)==proof.get(key),"offline/Windows oracle mismatch "+mode+" "+key)
  check(proof["presents"]==proof["sceneFrames"] and proof["gpuUploadVerifiedPixels"]==proof["verifiedPixels"],
        "scene coverage "+mode)
  # Independent tamper on recovered real evidence: same oracle must reject.
  tampered=dict(summary);tampered["sceneFrames"]+=1
  try:oracle.validate(tampered,rows)
  except ValueError:pass
  else:raise AssertionError("real trace count tampering accepted "+mode)
  metrics[mode]=proof
 if out is not None:
  check(not out.exists() or not any(out.iterdir()),"output must be empty")
  out.mkdir(parents=True,exist_ok=True)
  for name,data in files.items():(out/name).write_bytes(data)
 return {"passed":True,"log_bytes":LOG_BYTES,"log_sha256":LOG_SHA256,
         "recovered_files":len(files),"recovered_bytes":sum(map(len,files.values())),
         "smoke":metrics["smoke"],"soak":metrics["soak"],
         "negative_native":["bad-age","bad-ghost"],"offline_replay":True,
         "windows_rerun":False,"private_gpu_accepted":False,"production_changed":False}
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",type=Path);a=p.parse_args()
 print(json.dumps(replay(a.out),sort_keys=True))
if __name__=="__main__":
 try:main()
 except Exception as e:
  print("R10_REPLAY_FAILED",repr(e));raise SystemExit(17)
