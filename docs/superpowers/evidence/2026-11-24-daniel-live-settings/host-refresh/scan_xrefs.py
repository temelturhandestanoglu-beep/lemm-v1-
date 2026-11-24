#!/usr/bin/env python3
"""Read-only PE address and narrowly selected objdump xrefs; never runs the DLL."""
import argparse
import bisect
import json
from pathlib import Path
import re
import struct
import subprocess

BINARY=Path('/workspace/scratch/7aba58b42996/evidence/daniel-settings/reference-inputs/neuralhub_host.dll')
DATA=BINARY.read_bytes()
PE=struct.unpack_from('<I',DATA,0x3c)[0]
NSEC=struct.unpack_from('<H',DATA,PE+6)[0]
OPTSIZE=struct.unpack_from('<H',DATA,PE+20)[0]
OPT=PE+24
BASE=struct.unpack_from('<Q',DATA,OPT+24)[0]
SECTIONS=[]
for index in range(NSEC):
    at=OPT+OPTSIZE+40*index
    name=DATA[at:at+8].rstrip(b'\0').decode()
    size,rva,rawsize,offset=struct.unpack_from('<IIII',DATA,at+8)
    SECTIONS.append(dict(name=name,size=size,rva=rva,rawsize=rawsize,offset=offset))
def rva_offset(rva):
    for s in SECTIONS:
        if s['rva']<=rva<s['rva']+s['rawsize']:return s['offset']+rva-s['rva']
    raise ValueError(hex(rva))
def offset_rva(offset):
    for s in SECTIONS:
        if s['offset']<=offset<s['offset']+s['rawsize']:return s['rva']+offset-s['offset']
    raise ValueError(hex(offset))
PRVA,PSIZE=struct.unpack_from('<II',DATA,OPT+112+3*8)
POFF=rva_offset(PRVA)
FUNCTIONS=[struct.unpack_from('<III',DATA,at) for at in range(POFF,POFF+PSIZE,12)]
STARTS=[f[0] for f in FUNCTIONS]
def function(va):
    rva=va-BASE;i=bisect.bisect_right(STARTS,rva)-1
    if i>=0:
        a,b,u=FUNCTIONS[i]
        if a<=rva<b:return dict(start=hex(BASE+a),end=hex(BASE+b),rva=hex(a))
    return None
def scan(targets):
    matches=[]
    p=subprocess.Popen(['objdump','-d','-M','intel','--no-show-raw-insn',str(BINARY)],stdout=subprocess.PIPE,text=True)
    for line in p.stdout:
        m=re.match(r'^\s*([0-9a-f]+):\s+(.*)',line)
        if not m:continue
        va=int(m[1],16)
        for token in re.findall(r'\b(?:0x)?[0-9a-f]{9,16}\b',m[2]):
            target=int(token,16)
            if target in targets:
                matches.append(dict(source=hex(va),target=hex(target),label=targets[target],
                                    function=function(va),instruction=m[2].strip()))
    assert p.wait()==0
    return matches
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--target',action='append',default=[])
    ap.add_argument('--file-offset',action='append',default=[]);ap.add_argument('--out',type=Path)
    a=ap.parse_args();targets={}
    for value in a.target:
        address,_,label=value.partition('=');targets[int(address,16)]=label or address
    for value in a.file_offset:
        address,_,label=value.partition('=');targets[BASE+offset_rva(int(address,16))]=label or address
    result=dict(image_base=hex(BASE),targets={hex(k):v for k,v in targets.items()},xrefs=scan(targets))
    text=json.dumps(result,indent=2)
    if a.out:a.out.write_text(text+'\n')
    print(text)
if __name__=='__main__':main()
