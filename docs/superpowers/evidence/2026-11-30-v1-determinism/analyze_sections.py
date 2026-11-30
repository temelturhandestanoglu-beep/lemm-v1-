#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,os,re,struct,subprocess,zipfile
ROOT=Path('/var/tmp/lemmylevni-115-work/v1');ROOT.mkdir(parents=True,exist_ok=True)
PKGROOT=Path('/workspace/library-files/lemmylevni-1.1.4-20261130')
DOWNLOAD=Path('/var/tmp/lemmylevni-115-work/downloads')
LLVM=Path('/workspace/lemmylevni-tools/windows-cross/usr/lib/llvm-20/bin/llvm-readobj')
ROLES={'native':'opennr/MochizukiNative.dll','nr':'opennr/MochizukiNrRuntime.dll','nr-replay':'Olcum-Araclari/NR-TEKRAR.exe'}
ZIP_SHA={'1.1.3':'f6863aa078399ecebcbd6e2dafb28c314266ad01173439abbc2a79a8a2ebdf7f','1.1.4':'1cf57a85f5168b40b9937cd7f83d452c1c15798589ad6f986f4c4e23bf95faab'}
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
 with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def parse_pe(path):
 data=path.read_bytes();pe=struct.unpack_from('<I',data,60)[0]
 assert data[:2]==b'MZ' and data[pe:pe+4]==b'PE\0\0'
 machine,count,stamp,symbols,nsym,optsize,flags=struct.unpack_from('<HHIIIHH',data,pe+4)
 opt=pe+24;headersize=struct.unpack_from('<I',data,opt+60)[0]
 sections=[]
 for i in range(count):
  off=opt+optsize+i*40
  name=data[off:off+8].rstrip(b'\0').decode('ascii')
  vsize,rva,rawsize,rawptr=struct.unpack_from('<IIII',data,off+8)
  section=data[rawptr:rawptr+rawsize]
  sections.append(dict(index=i+1,name=name,virtual_size=vsize,rva=rva,raw_size=rawsize,raw_offset=rawptr,sha256=sha(section),virtual_payload_sha256=sha(section[:min(vsize,rawsize)])))
 return dict(path=str(path),bytes=len(data),sha256=sha(data),machine=hex(machine),pe_timestamp=stamp,pe_checksum=struct.unpack_from('<I',data,opt+64)[0],headers_size=headersize,headers_sha256=sha(data[:headersize]),sections=sections),data
def delta(a,b):
 pairs=min(len(a),len(b));different=[i for i in range(pairs) if a[i]!=b[i]]
 groups=0;last=-2
 for i in different:
  if i!=last+1:groups+=1
  last=i
 if len(a)!=len(b):groups+=1
 return dict(equal=a==b,old_bytes=len(a),new_bytes=len(b),different_byte_positions=len(different),length_delta=len(b)-len(a),contiguous_difference_ranges=groups)
report=dict(schema=1,method='SHA-256 of each PE section SizeOfRawData bytes, including on-disk alignment padding; virtual_payload_sha256 separately trims to min(VirtualSize, SizeOfRawData).',llvm_readobj_path=str(LLVM),llvm_readobj_sha256=file_sha(LLVM),packages={},binaries={},comparisons={})
for ver,folder in [('1.1.3','base113'),('1.1.4','package')]:
 archive=DOWNLOAD/f'Lemmylevni-{ver}-Tam.zip'
 zip_digest=file_sha(archive);assert zip_digest==ZIP_SHA[ver]
 report['packages'][ver]=dict(path=str(archive),sha256=zip_digest,expected_sha256=ZIP_SHA[ver],hash_verified=True)
 with zipfile.ZipFile(archive) as z:
  for role,relative in ROLES.items():
   path=PKGROOT/folder/relative
   result,data=parse_pe(path)
   member=f'Lemmylevni-{ver}-Tam/{relative}'
   archive_bytes=z.read(member)
   assert archive_bytes==data
   command=[str(LLVM),'--sections','--file-headers',str(path)]
   run=subprocess.run(command,capture_output=True,text=True)
   assert run.returncode==0
   log=ROOT/f'{ver}-{role}-llvm-readobj.txt';log.write_text(run.stdout+run.stderr)
   result.update(zip_member=member,zip_member_sha256=sha(archive_bytes),matches_verified_zip_member=True,section_command=command,section_command_exit_code=run.returncode,section_command_log=log.name,section_command_log_sha256=file_sha(log))
   if role=='native':result['build_stamp_literals']=sorted(set(x.decode() for x in re.findall(rb'0\.1\.0-lemmylevni-[A-Za-z0-9.\-]+',data)))
   if role=='nr-replay':
    duplicate=PKGROOT/folder/'Teshis/NR-Tekrar/NR-TEKRAR.exe'
    result['duplicate']=dict(path=str(duplicate),sha256=file_sha(duplicate),same_bytes=duplicate.read_bytes()==data)
    assert result['duplicate']['same_bytes']
   report['binaries'][ver+'-'+role]=result
for role in ROLES:
 old=report['binaries']['1.1.3-'+role];new=report['binaries']['1.1.4-'+role]
 oldbytes=Path(old['path']).read_bytes();newbytes=Path(new['path']).read_bytes()
 rows=[]
 assert [s['name'] for s in old['sections']]==[s['name'] for s in new['sections']]
 for a,b in zip(old['sections'],new['sections']):
  x=oldbytes[a['raw_offset']:a['raw_offset']+a['raw_size']];y=newbytes[b['raw_offset']:b['raw_offset']+b['raw_size']]
  rows.append(dict(name=a['name'],old_sha256=a['sha256'],new_sha256=b['sha256'],old_rva=a['rva'],new_rva=b['rva'],**delta(x,y)))
 report['comparisons'][role]=dict(file_delta=delta(oldbytes,newbytes),sections=rows,changed_sections=[r['name'] for r in rows if not r['equal']],identical_sections=[r['name'] for r in rows if r['equal']])
rebuilt=ROOT/'native-oldstamp/MochizukiNative.dll'
if rebuilt.is_file():
 result,data=parse_pe(rebuilt)
 command=[str(LLVM),'--sections','--file-headers',str(rebuilt)]
 run=subprocess.run(command,capture_output=True,text=True);assert run.returncode==0
 log=ROOT/'oldstamp-native-llvm-readobj.txt';log.write_text(run.stdout+run.stderr)
 result.update(section_command=command,section_command_exit_code=run.returncode,section_command_log=log.name,section_command_log_sha256=file_sha(log),build_stamp_literals=sorted(set(x.decode() for x in re.findall(rb'0\.1\.0-lemmylevni-[A-Za-z0-9.\-]+',data))))
 report['binaries']['oldstamp-native']=result
 old=report['binaries']['1.1.3-native'];oldbytes=Path(old['path']).read_bytes()
 rows=[]
 for a,b in zip(old['sections'],result['sections']):
  assert a['name']==b['name']
  x=oldbytes[a['raw_offset']:a['raw_offset']+a['raw_size']];y=data[b['raw_offset']:b['raw_offset']+b['raw_size']]
  rows.append(dict(name=a['name'],old_sha256=a['sha256'],new_sha256=b['sha256'],old_rva=a['rva'],new_rva=b['rva'],**delta(x,y)))
 report['comparisons']['oldstamp-native']=dict(file_delta=delta(oldbytes,data),sections=rows,changed_sections=[r['name'] for r in rows if not r['equal']],identical_sections=[r['name'] for r in rows if r['equal']],outside_headers_and_version_resource_equal=all(r['equal'] for r in rows if r['name']!='.rsrc'))
(ROOT/'section-comparison.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({role:dict(changed_sections=row['changed_sections'],identical_sections=row['identical_sections'],file_delta=row['file_delta']) for role,row in report['comparisons'].items()},indent=2))
