"""Parser-only PE fixture. These bytes are never executed or packaged."""
from pathlib import Path
import hashlib
import re
import struct

ROOT=Path(__file__).resolve().parents[2]
ADDED={'LemmylevniBeginFrame103','LemmylevniEndFrame103'}
OLD='3a7ba12f2f4fb24551ff6143eb1aba1ca06e2f9a8c5f1242e518ae7148db3a56'
NEW='7b303a769e884742f05217f8f0b885841f11b7bc4fdc40e6760bda2cecf3a117'

def exports(current=True,definition=None):
    result=[]
    names=set();ordinals=set()
    text=(ROOT/'OptiScaler/Source.def').read_text() if definition is None else definition
    for line in text.splitlines():
        match=re.match(r'\s*([A-Za-z0-9_?$@]+).*?\s@(\d+)(?:\s|$)',line)
        if match:
            name,ordinal=match[1],int(match[2])
            if name in names or ordinal in ordinals:
                raise ValueError('Duplicate explicit export name or ordinal: '+line)
            names.add(name);ordinals.add(ordinal)
            if current or name not in ADDED:result.append((ordinal,name))
    return sorted(result)

def digest(rows):return hashlib.sha256(''.join(f'{n}\t{name}\n' for n,name in sorted(rows)).encode()).hexdigest()

def pe(base,rows):
    data=bytearray(base)
    count=max(n for n,_ in rows)
    functions=0x1140;names=functions+4*count;ordinals=names+4*len(rows);strings=ordinals+2*len(rows)
    total=strings-0xe00+sum(len(name)+1 for _,name in rows)
    data.extend(bytes(max(0,total+512-len(data))))
    peoff=struct.unpack_from('<I',data,60)[0];optional=peoff+24
    section=optional+struct.unpack_from('<H',data,peoff+20)[0]
    struct.pack_into('<I',data,section+8,len(data)-0x200)
    struct.pack_into('<I',data,section+16,len(data)-0x200)
    struct.pack_into('<II',data,optional+112,0x1100,total-0x300)
    struct.pack_into('<IIHH7I',data,0x300,0,0,0,0,0,1,count,len(rows),functions,names,ordinals)
    for i,(ordinal,name) in enumerate(sorted(rows,key=lambda x:x[1])):
        struct.pack_into('<I',data,functions-0xe00+4*(ordinal-1),0x1000)
        struct.pack_into('<I',data,names-0xe00+4*i,strings)
        struct.pack_into('<H',data,ordinals-0xe00+2*i,ordinal-1)
        encoded=name.encode()+b'\0';data[strings-0xe00:strings-0xe00+len(encoded)]=encoded;strings+=len(encoded)
    return bytes(data)
