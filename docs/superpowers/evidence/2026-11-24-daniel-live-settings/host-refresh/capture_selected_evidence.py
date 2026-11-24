#!/usr/bin/env python3
"""Record only selected static instructions from an exact read-only host image."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import scan_xrefs as pe

OUT=Path(__file__).resolve().parent
# Ranges are VA offsets (RVA), not raw file offsets. End is exclusive.
GROUPS={
 '01-present-refresh-chain': [
  ('Present/Present1 hook registration; names retained in string evidence',0xaef0,0xaf3e),
  ('Present pre-work and original callback (normal timing-disabled path)',0xa1d8,0xa1f1),
  ('Present1 pre-work and original callback (normal timing-disabled path)',0xa47e,0xa497),
  ('Recognized device queue and event 3 / phase 1 publication',0x9da9,0x9e27),
  ('Listener interest and callback slots',0x803ad,0x80407),
  ('Listener callback with event and phase',0x80467,0x8047a),
  ('NR callback event discriminator',0x1fcf7,0x1fd09),
  ('NR callback: event 3, backend selection, phase 1',0x1fd8a,0x1fdcb),
  ('Periodic refresh: old counter > 119 OR generation mismatch',0x1d0ce,0x1d102),
  ('Initial NR snapshot and callback registration',0x2001a,0x200ac),
  ('NR interest includes phase bits 1 and 2 for event 3',0x1e9d0,0x1ea29),
 ],
 '02-ini-stamp-and-cache': [
  ('Game INI timestamp/size read',0x91992,0x91a55),
  ('Settings INI timestamp/size read',0x91a55,0x91b0f),
  ('Generation, existence, last-write and size comparisons',0x91b0f,0x91b5a),
  ('Changed files are re-enumerated',0x91b5a,0x91bd7),
  ('String-value cache clear and new stamps',0x91bd7,0x91c74),
  ('Cache miss loads effective settings',0x91c74,0x91cc3),
  ('Effective loader and normalization',0xda830,0xda8b9),
  ('Scope branch: per-game scope zero jumps to dcd8b',0xdcc58,0xdcc91),
  ('Per-game scope zero uses game then settings.ini',0xdcd8b,0xdcdf2),
  ('Win32 INI profile read arguments',0xba263,0xba287),
 ],
 '03-four-nr-fields': [
  ('Snapshot captures generation',0x1385a,0x1386d),
  ('Tone and structure use typed float getter',0x139f5,0x13a1d),
  ('Passes read and clamp 1..3',0x13b28,0x13ba6),
  ('Quality comparison Superfast',0x145a9,0x145d8),
  ('Quality comparison Fast and mapping Reference=0,Fast=1,Superfast=2',0x14617,0x1469d),
  ('Typed integer getter calls stamp-aware getter',0x8c29d,0x8c2bd),
  ('Typed float getter calls stamp-aware getter',0x8c443,0x8c462),
  ('NR evaluate reads current quality',0x1efa1,0x1efb7),
  ('Quality goes into prepare descriptor',0x1f3c6,0x1f3d3),
  ('Prepare descriptor submitted through internal backend',0x1f43e,0x1f455),
  ('Quality goes into run descriptor',0x1f897,0x1f8a4),
  ('Tone and structure go into run descriptor',0x1f8f7,0x1f93c),
  ('Passes goes into run descriptor',0x1f9a9,0x1f9b5),
  ('Run descriptor submitted',0x1faa2,0x1fab0),
  ('Internal prepare/run table slots (+0x38/+0x40)',0x62a18,0x62ae9),
 ],
 '04-pipeline-refresh': [
  ('Pipeline compatibility check and asynchronous rebuild',0xd20f,0xd2a5),
  ('Worker builds requested pipeline settings',0xc3c2,0xc42d),
  ('Worker completion log and state',0xc57f,0xc5c4),
 ],
 '05-game-path-resolution': [
  ('HostStart validates paths and delegates with HostArgs',0x60a40,0x60adb),
  ('INI path argument at HostArgs+0x20',0x61835,0x6185a),
  ('Parent directory plus neuralhub.ini',0x61c17,0x61ca0),
  ('Global store settings.ini suffix',0x61f7f,0x62008),
  ('Local game INI write-open and fallback condition',0x62049,0x620e6),
  ('Profile fallback can replace active path',0x623cf,0x623fc),
  ('Effective source label game',0xdce73,0xdce7f),
  ('Effective source label settings.ini',0xdd113,0xdd11e),
 ],
}
rows=[]
p=subprocess.Popen(['objdump','-d','-M','intel','--no-show-raw-insn',str(pe.BINARY)],stdout=subprocess.PIPE,text=True)
for line in p.stdout:
 m=re.match(r'^\s*([0-9a-f]+):\s+(.*)',line)
 if m:
  rva=int(m[1],16)-pe.BASE
  if any(a<=rva<b for ranges in GROUPS.values() for _,a,b in ranges):rows.append((rva,line.rstrip()))
assert p.wait()==0
manifest={'binary_sha256':hashlib.sha256(pe.DATA).hexdigest(),'bytes':len(pe.DATA),'image_base':hex(pe.BASE),'excerpts':[]}
for name,ranges in GROUPS.items():
 text=[f'# Exact host static excerpts: {name}',f'# Image base {pe.BASE:#x}; addresses below are VAs. No DLL execution.', '']
 for label,a,b in ranges:
  selected=[line for rva,line in rows if a<=rva<b]
  text.extend([f'## {label} | RVA {a:#x}..{b:#x}',*selected,''])
 out=OUT/(name+'.txt');out.write_text('\n'.join(text))
 manifest['excerpts'].append({'file':out.name,'instructions':sum(1 for rva,_ in rows if any(a<=rva<b for _,a,b in ranges)),'ranges':[{'label':label,'start_rva':hex(a),'end_rva_exclusive':hex(b)}for label,a,b in ranges]})
strings={
 'Present':0xe69159,'Present1':0xe8279c,'NoPresentHook':0xe74e7d,'WrongSwapchain':0xe84e5d,
 'FirstPresentedDevice':0xe8a145,'Quality':0xe65dc2,'Passes':0xe6c723,'Tone':0xe65c65,'Structure':0xe65c14,
 'Superfast':0xe68a5e,'Fast':0xe68a6d,'PipelineRebuild':0xe787b3,'PipelineDone':0xe6eb9d,
 'GameSource':0xe7848c,'GlobalSource':0xe75273,'MigrationSource':0xe7b119,'HostPathsLog':0xe6e016,
}
manifest['strings']=[]
for label,rva in strings.items():
 off=pe.rva_offset(rva);end=pe.DATA.index(0,off)
 manifest['strings'].append({'label':label,'rva':hex(rva),'file_offset':hex(off),'text':pe.DATA[off:end].decode('utf8')})
manifest['nr_schema_descriptors']=[]
def cstring(va):
 off=pe.rva_offset(va-pe.BASE)
 return pe.DATA[off:pe.DATA.index(0,off)].decode('utf8')
for descriptor_rva in [0x22c830,0x22c8b0,0x22c9b0,0x22cbb0]:
 off=pe.rva_offset(descriptor_rva)
 key,section,ini_key=struct.unpack_from('<QQQ',pe.DATA,off)
 default=struct.unpack_from('<Q',pe.DATA,off+0x20)[0]
 manifest['nr_schema_descriptors'].append({'rva':hex(descriptor_rva),'name':cstring(key),'section':cstring(section),'ini_key':cstring(ini_key),'default':cstring(default),'scope_byte_at_0x54':pe.DATA[off+0x54]})
(OUT/'selected-evidence-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'sha256':manifest['binary_sha256'],'bytes':manifest['bytes'],'files':[{k:v for k,v in f.items() if k!='ranges'} for f in manifest['excerpts']]}))
