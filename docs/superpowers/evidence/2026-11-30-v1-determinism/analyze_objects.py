#!/usr/bin/env python3
from pathlib import Path
import argparse,hashlib,json,struct
ROOT=Path('/var/tmp/lemmylevni-115-work/v1')
OLD=Path('/workspace/library-files/lemmylevni-1.1.3-final2-validation-20261130/native')
NEW=Path('/workspace/library-files/lemmylevni-1.1.4-20261130/final-native')
ap=argparse.ArgumentParser()
ap.add_argument('--new-native-directory',type=Path)
ap.add_argument('--roles',nargs='+',default=['native','nr'])
ap.add_argument('--output',type=Path,default=ROOT/'object-comparison.json')
args=ap.parse_args()
def sha(b):return hashlib.sha256(b).hexdigest()
def parse(path):
 data=path.read_bytes();first,second=struct.unpack_from('<HH',data)
 if (first,second)==(0,0xffff):
  count,symbols,nsym=struct.unpack_from('<III',data,44);header=56;sym_size=20
 else:
  machine,count,stamp,symbols,nsym,optsize,flags=struct.unpack_from('<HHIIIHH',data);header=20+optsize;sym_size=18
 string_start=symbols+nsym*sym_size
 strings=data[string_start:]
 sections=[]
 for i in range(count):
  offset=header+i*40;name=data[offset:offset+8].rstrip(b'\0')
  if name.startswith(b'/'):
   pos=int(name[1:]);name=strings[pos:].split(b'\0',1)[0]
  rawsize,rawptr,relocptr,lineptr,nreloc,nline,flags=struct.unpack_from('<IIIIHHI',data,offset+16)
  raw=data[rawptr:rawptr+rawsize] if rawptr else b''
  reloc=data[relocptr:relocptr+nreloc*10] if relocptr else b''
  sections.append(dict(index=i+1,name=name.decode(errors='replace'),raw_size=rawsize,raw_sha256=sha(raw),relocation_count=nreloc,relocations_sha256=sha(reloc)))
 return dict(bytes=len(data),sha256=sha(data),sections=sections)
report=dict(schema=1,old_root=str(OLD),new_root=str(args.new_native_directory or NEW),roles={})
for role in args.roles:
 new_directory=args.new_native_directory if role=='native' and args.new_native_directory else NEW/role
 old={p.name:p for p in (OLD/role/'obj').glob('*.obj')};new={p.name:p for p in (new_directory/'obj').glob('*.obj')}
 assert set(old)==set(new)
 rows=[]
 for name in sorted(old):
  a=parse(old[name]);b=parse(new[name]);changed=[]
  for index in range(max(len(a['sections']),len(b['sections']))):
   x=a['sections'][index] if index<len(a['sections']) else None;y=b['sections'][index] if index<len(b['sections']) else None
   if x!=y:changed.append(dict(index=index+1,old=x,new=y))
  rows.append(dict(object=name,old_path=str(old[name]),new_path=str(new[name]),old_sha256=a['sha256'],new_sha256=b['sha256'],whole_object_equal=a['sha256']==b['sha256'],old_sections=len(a['sections']),new_sections=len(b['sections']),changed_sections=changed,all_section_data_and_relocations_equal=not changed))
 report['roles'][role]=dict(objects=len(rows),whole_objects_equal=sum(x['whole_object_equal'] for x in rows),objects_with_equal_sections=sum(x['all_section_data_and_relocations_equal'] for x in rows),changed_objects=[x['object'] for x in rows if not x['all_section_data_and_relocations_equal']],records=rows)
args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
for role,result in report['roles'].items():
 print(role,{k:result[k] for k in ['objects','whole_objects_equal','objects_with_equal_sections','changed_objects']})
 for row in result['records']:
  if row['changed_sections']:
   from collections import Counter
   print(row['object'],'changed_sections',len(row['changed_sections']),'names',dict(Counter(x['old']['name'] if x['old'] else '<new>' for x in row['changed_sections'])))
