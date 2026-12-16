"""One DirectCraft++ 1.1.5 profile. No renderer, compiler, slot names or capture as input.

The profile describes the two render modes in createPipeline at the pinned commit.
Keep inactive members identical to the zero-initialized D3D12 structs. See NOTICE.
"""
from hashlib import sha1, sha256
from struct import pack, unpack_from

REV = '4f1d9773811a6d8c8444c89c54867cf52fec0f43'
BUILD = sha256(('duclam2011dz/DirectCraftPP@'+REV+'/sm5/strict/v1').encode()).digest()
# Independent values sealed before WARP in Windows job 153570404035. Roles in
# order: serialized root, conventional VS, packed VS, PS. Unknown builds fail.
PINS = tuple(bytes.fromhex(h) for h in (
    '099d9aeb2a3a38b4c2ae153de234f24cd6451ee5a31f69abf817d91864bf5201',
    '063f6c00471d900734675e24fafa06e833fbb32108978ae5565c482edf81c953',
    '2d060046077799cbbd60f691688de381201421a18da238889644e3daa63187b2',
    '8d05c0db6c9cc1e0e8ef17342e7f964b40e6fa7b4c7ce3e2b48fb848dc0e2180',
))
BATCH = 'b22d049166cbb1a02688344ccadf7b11788bfae533fa826cb752ba8aecb9ac5d'
FLOAT = ((b'POSITION',6,0),(b'NORMAL',6,12),(b'TEXCOORD',16,24),
         (b'COLOR',2,32),(b'AO',41,48),(b'MATERIAL',42,52))
PACKED = ((b'PACKED_POSITION',42,0),(b'PACKED_ATTRIBUTES',42,4))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def links(records, refs):
    # lab.exe emits P0..Pn anew for every u-import. Recover the exact source
    # associated with each value even if another descriptor aliases its key.
    by_name={(name,ver):key for name,ver,key in refs}
    expected={(f'P{i}'.encode('ascii'),1):r for i,r in enumerate(records)}
    need(len(refs)==len(records)==len(set(records)) and expected.keys()==by_name.keys(),
         'missing or duplicate group')
    return {(sha256(row).digest(),by_name[name]) for name,row in expected.items()}


def chunks(data):
    need(type(data) is bytes and 36 <= len(data) <= 1 << 20 and data[:4]==b'DXBC','header')
    version,n,count = unpack_from('<III',data,20)
    need(version==1 and n==len(data) and 1<=count<=32 and 32+4*count<=n,'size')
    pos = 32+4*count
    parts = {}
    for offset in unpack_from(f'<{count}I',data,32):
        need(offset == pos and pos+8 <= n, 'directory')
        tag,size = unpack_from('<4sI',data,pos)
        pos += 8+size
        need(tag not in parts and pos <= n, 'chunk')
        parts[tag] = data[offset+8:pos]
    need(pos==n, 'trailing')
    return parts


def _inputs(pins, build, blobs):
    need(type(build) is bytes and build==BUILD, 'build')
    need(len(pins)==len(blobs)==4 and all(type(h) is bytes and len(h)==32 for h in pins)
         and len(set(pins))==4, 'inventory')
    catalog = {}
    for b in blobs:
        need(type(b) is bytes and 36<=len(b)<=1<<20, 'blob')
        catalog[sha256(b).digest()]=b
    need(set(pins)==catalog.keys(), 'wrong input set')
    ordered = tuple(catalog[h] for h in pins)
    signature = chunks(ordered[0])
    need(signature.keys()=={b'RTS0'} and signature[b'RTS0'][:4]==pack('<I',1),'root')
    for stage,code in zip((1,1,0),ordered[1:]):
        parts=chunks(code)
        programs=[parts[t] for t in (b'SHEX',b'SHDR') if t in parts]
        need(len(programs)==1 and b'DXIL' not in parts and len(programs[0])>=8,'legacy SM5')
        token,words=unpack_from('<II',programs[0])
        need(token==((stage<<16)|0x50) and words*4==len(programs[0]),'shader stage')
    return ordered


def _record(root, vs, ps, kind, wire):
    outline,overlay = kind=='outline',kind=='overlay'
    layout = PACKED if kind=='packed' else FLOAT
    body,raw = bytearray(),bytearray()
    for blob in (root,vs,ps):
        ident=sha1(blob).digest()
        raw += pack('<cI',b'B',20+len(blob))+ident+blob
        body += ident
    body += bytes(60+8)
    blend=(1,0,5,6,1,2,6,1,0) if overlay else (0,)*9
    body += pack('<9IB3x',*blend,15)+bytes(7*40)
    body += pack('<I',0xffffffff)
    body += pack('<IIIiffIIIII',2 if wire and not outline else 3,1,0,0,0,0,1,0,0,0,0)
    body += pack('<III',int(not overlay),int(not (overlay or outline)),4 if outline else 2)+bytes(40)
    need(len(body)==548,'fixed state size')
    body += pack('<I',len(layout))
    for semantic,fmt,offset in layout:
        body += pack('<I',len(semantic))+semantic+pack('<6I',0,fmt,0,offset,0,0)
    body += pack('<16I',0,2 if outline else 3,1,28,*([0]*7),40,1,0,0,0)
    return bytes(raw+pack('<cI',b'G',len(body))+body)


def plan(pins, build, blobs, wire):
    need(type(wire) is bool,'unknown mode')
    root,vs,packed,ps=_inputs(pins,build,blobs)
    return tuple(_record(root,packed if mode=='packed' else vs,ps,mode,wire)
                 for mode in ('outline','overlay','float','packed'))


def unpack(data, expected):
    need(type(data) is bytes and 4 <= len(data) <= 16<<20 and 0 < expected <= 8 and
         unpack_from('<I',data)[0]==expected,'record count')
    pos,rows=4,[]
    for _ in range(expected):
        need(pos+4<=len(data),'short length')
        n,=unpack_from('<I',data,pos)
        pos+=4
        need(0<n<=len(data)-pos,'short record')
        rows.append(data[pos:pos+n])
        pos+=n
    need(pos==len(data),'unexpected tail')
    return tuple(rows)
