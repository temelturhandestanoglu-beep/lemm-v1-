#!/usr/bin/env python3
"""Bounded lossless text evidence in a GitHub job log, independent of artifact quota."""
import argparse,base64,gzip,hashlib,json
from pathlib import Path
FILES=("build.json","smoke.json","smoke.jsonl","smoke.stderr.log","smoke.exit",
       "smoke-verification.json","soak.json","soak.jsonl","soak.stderr.log","soak.exit",
       "soak-verification.json")
def main():
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True)
 a=p.parse_args();root=a.root
 for name in FILES:
  f=root/name
  if not f.is_file():
   print("EVIDENCE_MISSING",name);raise SystemExit(17)
  raw=f.read_bytes()
  if len(raw)>64*1024*1024:
   print("EVIDENCE_OVERSIZE",name,len(raw));raise SystemExit(17)
  packed=gzip.compress(raw,compresslevel=9,mtime=0)
  if len(packed)>8*1024*1024:
   print("EVIDENCE_COMPRESSED_OVERSIZE",name);raise SystemExit(17)
  encoded=base64.b64encode(packed).decode("ascii")
  chunks=[encoded[i:i+3000] for i in range(0,len(encoded),3000)]
  print("EVIDENCE_FILE "+json.dumps({"name":name,"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
      "gzipSize":len(packed),"gzipSha256":hashlib.sha256(packed).hexdigest(),"chunks":len(chunks)},
      separators=(",",":")))
  for i,c in enumerate(chunks):print("EVIDENCE_CHUNK",name,i,c)
  print("EVIDENCE_END",name)
 print("EVIDENCE_ALL_VERIFIED",len(FILES))
if __name__=="__main__":main()
