#!/usr/bin/env python3
"""Replay full R7 Windows job-log evidence without GitHub artifact dependency.

Usage: python replay_ci_log.py
Optional: --out /safe/empty/directory to recover all eleven original files.
Does not launch games, vendor host, or Windows executables.
"""
import argparse
import base64
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

EXPECTED = {
 "build.json","smoke.json","smoke.jsonl","smoke.stderr.log","smoke.exit",
 "smoke-verification.json","soak.json","soak.jsonl","soak.stderr.log",
 "soak.exit","soak-verification.json"
}
def sha(data):return hashlib.sha256(data).hexdigest()
def require(ok,why):
 if not ok:raise ValueError(why)

def replay(root,output):
 parts=sorted((root/"job-log").glob("part-*.txt"))
 require(len(parts)==12,"missing or extra archived job-log segments")
 for index,part in enumerate(parts,1):
  require(part.name==f"part-{index:03d}.txt","noncontiguous job-log segments")
 data=b"".join(part.read_bytes() for part in parts)
 text=data.decode("utf-8")
 require(len(text)==3312584 and len(data)==3312588 and sha(data)=="2fef7dbfaaf250317e31b08dd538f4d66bf67ee6978129b66250013815aac94a","archived job log hash/byte length differs")
 meta={};chunks={};ended=set();all_count=0
 for line in text.splitlines():
  if " EVIDENCE_FILE " in line:
   row=json.loads(line.split(" EVIDENCE_FILE ",1)[1])
   name=row["name"]
   require(name in EXPECTED and name not in meta,"duplicate or unknown receipt")
   meta[name]=row;chunks[name]={}
  elif " EVIDENCE_CHUNK " in line:
   payload=line.split(" EVIDENCE_CHUNK ",1)[1]
   name,index,value=payload.split(" ",2)
   require(name in chunks and name not in ended,"chunk outside file")
   index=int(index)
   require(index not in chunks[name] and index>=0,"duplicate chunk index")
   chunks[name][index]=value
  elif " EVIDENCE_END " in line:
   name=line.split(" EVIDENCE_END ",1)[1].strip()
   require(name in chunks and name not in ended,"duplicate or unknown end marker")
   ended.add(name)
  elif " EVIDENCE_ALL_VERIFIED " in line:
   all_count=int(line.split(" EVIDENCE_ALL_VERIFIED ",1)[1].strip())
 require(set(meta)==EXPECTED and ended==EXPECTED and all_count==11,"incomplete receipts")
 original={}
 for name in sorted(EXPECTED):
  m=meta[name];rows=chunks[name]
  require(m["chunks"]==len(rows) and set(rows)==set(range(len(rows))),"missing numbered chunk "+name)
  packed=base64.b64decode("".join(rows[i] for i in range(len(rows))),validate=True)
  require(len(packed)==m["gzipSize"] and sha(packed)==m["gzipSha256"],"compressed digest "+name)
  raw=gzip.decompress(packed)
  require(len(raw)==m["size"] and sha(raw)==m["sha256"],"raw digest "+name)
  original[name]=raw
 if output:
  require(not output.exists() or not list(output.iterdir()),"output directory must be empty")
  output.mkdir(parents=True,exist_ok=True)
  for name,raw in original.items():(output/name).write_bytes(raw)

 module_path=root/"oracle"/"verify.py"
 require(module_path.is_file(),"independent oracle absent")
 # Verify Git blob identity without external Git dependencies.
 raw_oracle=module_path.read_bytes()
 import hashlib as _hashlib
 git_blob=_hashlib.sha1(b"blob "+str(len(raw_oracle)).encode()+b"\0"+raw_oracle).hexdigest()
 require(git_blob=="bb8b3ce0fc0ef2f9d2ddfae4a2cd47de332722ba","oracle source changed")
 spec=importlib.util.spec_from_file_location("ll20_r7_replay_oracle",module_path)
 oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(oracle)
 oracle.self_test()
 observations={}
 for mode in ("smoke","soak"):
  report=json.loads(original[mode+".json"])
  raw_events=original[mode+".jsonl"]
  events=[json.loads(row) for row in raw_events.splitlines()]
  result=oracle.validate(report,events,mode)
  receipt=json.loads(original[mode+"-verification.json"])
  require(receipt["passed"] is True and receipt["eventsSha256"]==sha(raw_events) and
          receipt["summarySha256"]==sha(original[mode+".json"]),"original CI verifier hashes differ")
  require(receipt["counts"]==result["counts"] and receipt["cycles"]==result["cycles"] and
          receipt["events"]==result["events"],"original CI verifier semantic result differs")
  require(original[mode+".exit"]==b"0","native child did not exit zero")
  require(result["counts"]["gpuChecks"]==result["counts"]["presentsA"]+result["counts"]["presentsB"],"unproven frame")
  observations[mode]=result
 build=json.loads(original["build.json"])
 require(build["schema"]=="Lemmylevni.R7Build.1" and
         build["production"]=="0682aaf702b94386e37fbe94720b37cd69c7f7ad" and
         build["sha"]=="f771b49e72ac3c880764392b320d7521210819ab" and
         build["run"]=="44900123245" and
         build["hostUsed"] is False and build["rx9070xtUsed"] is False and
         build["actualGameUsed"] is False and
         build["sourceSha256"]=="601069bafc73ebd586e4865a90393ce8cd3962b617f1dfad6e147cb16b19f2cc" and
         build["binarySha256"]=="6e04c5924cc3cc94549042ba165b4c6548227b78c0ae1cdfaf5df2cd14112265","build provenance mismatch")
 return dict(passed=True,logBytes=len(data),logTextSha256=sha(data),
             recoveredFiles=len(original),
             totalRecoveredBytes=sum(len(v) for v in original.values()),
             smoke=observations["smoke"],soak=observations["soak"])

def main():
 p=argparse.ArgumentParser();p.add_argument("--out",type=Path)
 args=p.parse_args()
 print(json.dumps(replay(Path(__file__).resolve().parent,args.out),sort_keys=True))
if __name__=="__main__":main()
