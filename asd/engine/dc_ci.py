"""Reproduce DirectCraft++ 1.1.5 pipeline requests in isolated Windows CI.

No game build, install, injection, registration or downloads from moving heads.
Only two reviewed renderer methods, the HLSL, project version and MIT license.
"""
from contextlib import chdir
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import build_opener

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
import dc_plan as dc
import dc_recover
import dc_start
import amd_install as amd
import amd_compat
from cache_audit import NoRedirect
from compare import ids,rows
from dc_plan import need
from experiment import TARGETS, lab, plugin, soc
from o_select import packet
from phase2 import checked
from phase11 import BASE, check_desc, field, metadata, fixture_fits, Snapshot
from v_consumer import scope
from w_baseline import fingerprint

SRC = {
    'LICENSE': (1084,'99c5c5233d409dcf66e8fbaa1d57ae41106c9a15ace357581d83e0feea4fb6bf'),
    'CMakeLists.txt': (4688,'d5e2b59ceaf6ed5cb8857d1a329d83acbc987645bbc6c24da76daa8432c86c6f'),
    'src/renderer/d3d12_renderer.cpp': (35083,'4a852c7dcfeb85acd540c8dd518f49c1bdccabc56bd99a8291e2f7831b21cc7b'),
    'shaders/voxel.hlsl': (2944,'e9da43345c6720f2e175756a852b41e74f697d722d418cd36184fca2c9b10d9b')
}
URL = 'https://raw.githubusercontent.com/duclam2011dz/DirectCraftPP/'+dc.REV+'/'


def fetch(path,n):
    with build_opener(NoRedirect()).open(URL+path,timeout=25) as r:
        return r.read(n+1)


def inputs(work, read=fetch):
    source={}
    for path,(n,h) in SRC.items():
        blob=read(path,n)
        need(len(blob)==n and sha256(blob).hexdigest()==h,'unverified source '+path)
        source[Path(path).name]=blob
    fragment=b''.join(source['d3d12_renderer.cpp'].splitlines(keepends=True)[87:108])
    need(sha256(fragment).hexdigest()=='ba8e057ea963c9601d734964b455aa8f4ed267ec5436c549162412f6d625d2da',
         'unexpected renderer methods')
    (work/'LICENSE').write_bytes(source['LICENSE'])
    (work/'dc_fragment.inc').write_bytes(fragment)
    (work/'voxel.hlsl').write_bytes(source['voxel.hlsl'])
    print('DC_SOURCE commit='+dc.REV+' version=1.1.5 verified=4')


def native(work, mode, reject=False):
    result=subprocess.run([work/'dc_oracle.exe',mode],cwd=work,capture_output=True,timeout=60)
    line=result.stdout.decode('utf8','replace').strip()
    errors=result.stderr.decode('utf8','replace').strip()
    if reject:
        need(result.returncode==1 and 'DC_NATIVE FAIL' in errors,'wrong descriptor accepted')
    else:
        print(line)
        need(result.returncode==0 and 'DC_NATIVE mode='+mode+' ' in line,errors)
        if mode!='shaders':
            need(('compiled=0 reused=6' if mode=='verify' else 'compiled=6 reused=0') in line,
                 'unexpected runtime shader compilation')


def produce(work):
    inputs(work)
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/utf-8','/O2','/DNOMINMAX',
                    '/I',work,HERE/'dc_oracle.cpp'],cwd=work,check=True,timeout=90)
    native(work,'shaders')
    blobs=tuple((work/(name+'.bin')).read_bytes() for name in ('root','vs','packed','ps'))
    pins=tuple(sha256(blob).digest() for blob in blobs)
    print('DC_SHADERS sha256='+' '.join(p.hex() for p in pins))
    need(pins==dc.PINS,'compiler or root drift')
    # Independent prediction must be sealed before the first reference capture.
    solid,wire=[dc.plan(dc.PINS,dc.BUILD,blobs[::-1],mode) for mode in (False,True)]
    unique=tuple(dict.fromkeys(solid+wire))
    need(len(unique)==7 and not (work/'ref.batch').exists(),'premature reference')
    data=packet(unique)
    print('DC_READY sha256='+sha256(data).hexdigest())
    need(sha256(data).hexdigest()==dc.BATCH,'descriptor pin')
    path=work/'ready.batch'
    path.write_bytes(data)
    native(work,'reference')
    reference=dc.unpack((work/'ref.batch').read_bytes(),8)
    for i,(a,b) in enumerate(zip(solid+wire,reference)):
        if a!=b:
            offset=next((j for j,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
            raise ValueError(f'wrong descriptor row={i} sizes={len(a)},{len(b)} offset={offset}')
    native(work,'verify')
    expected=(work/'reference.rgba').read_bytes()
    actual=(work/'verify.rgba').read_bytes()
    size=64*64*4
    images=[actual[i:i+size] for i in range(0,len(actual),size)]
    need(len(actual)==size*8 and actual==expected and len(set(images))==7 and
         images[0]==images[4], 'rendered frames differ or alias')
    print('DC_PIXELS pairs=8 equal=32768 different=0 distinct=7 nonempty=8')
    for wrong in (data[:-1],data+b'!',data[:-1]+bytes([data[-1]^1]),
                  packet(unique[:-1]+unique[:1])):
        path.write_bytes(wrong)
        native(work,'verify',True)
    path.write_bytes(data)
    # A corrupt, otherwise same-length shader must be rejected before WARP.
    vs=work/'vs.bin'
    saved=vs.read_bytes()
    vs.write_bytes(saved[:-1]+bytes([saved[-1]^1]))
    native(work,'verify',True)
    vs.write_bytes(saved)
    print('DC_MATCH full=8/8 solid=4/4 wire=4/4 unique=7 rejected=5')
    (work/'startup.batch').write_bytes(packet(solid))
    dc_start.run(work)
    return pins,solid,wire,reference


def compile_batch(folder,records,dll):
    # Fixed states can have different source keys and share one AMD value key.
    n=len(records)
    version,family,abi=TARGETS['RDNA4']
    with chdir(folder):
        Path('in.batch').write_bytes(packet(records))
        status=checked(lab,'u-import','in.batch','local.sodb')
        need(status.count('roundtrip=ok')==n and status.count('gc tag=G ')==n,'import')
        checked(soc,'checkpoint-db','local.sodb')
        source=ids('local')
        need(len(source)==n and scope(Path('local.sodb').read_bytes(),n,0)==n,'SODB')
        path=Path('local.psdb')
        out=checked(soc,'compile','--plugin',dll,'--adapter-family',family,
                    '--abi',abi,'local.sodb',path)
        need(f'Create PSO: {n} (0 failed)' in out,'offline compilation')
        check_desc(out,BASE)
        need(tuple(field(out,k) for k in ('Compiler Version','Adapter Family','ABI Version'))==
             (version,family,abi),'compiler metadata')
        need(rows(path,'PRAGMA quick_check')==[('ok',)] and not rows(path,'PRAGMA foreign_key_check'),
             'PSDB integrity')
        need(fixture_fits(Snapshot(metadata(path,'app_id'),metadata(path,'compiler_id'),set(),{}),
                          'RDNA4'),'wrong identity')
        refs=rows(path,'SELECT a.key,a.version,b.key FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid '
                  'JOIN keys b ON b.keyid=g.valuekeyid')
        groups=dc.links(records,refs)
        keys={key for key, in rows(path,'SELECT key FROM keys')}
        payload=rows(path,'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON k.keyid=v.keyid')
        values={(k,t,sha256(b).digest()) for k,t,b in payload if b}
        need(len(refs)==len(groups)==n and {r[-1] for r in groups}==keys and
             0<len(keys)<=n and len(payload)==len(values)==2*len(keys) and
             all(len({t for k,t,h in values if k==key})==2 for key in keys), 'output coverage')
        print(f'DC_AMD source={n} groups={len(groups)} keys={len(keys)} values={len(values)} '
              f'payload={fingerprint(payload)}')
        return source,groups,values


def recover(home, sample):
    # Only the SDK export and pinned recipe feed the new planner. There is
    # no shader source, sidecar root, old batch or reference in the replay dir.
    src=home/'two-source'
    src.mkdir()
    with chdir(src):
        Path('two.batch').write_bytes(packet(sample))
        status=checked(lab,'u-import','two.batch','sample.sodb')
        need(status.count('roundtrip=ok')==2,'two-row sample import')
        checked(soc,'checkpoint-db','sample.sodb')
        need('V SDK graphics=2 compute=0' in checked(lab,'v-inspect','sample.sodb'),'SDK inspection')
        need('DC_BINDINGS rows=2 device=0' in checked(lab.with_name('dc_read.exe')),'SDK extraction')
        extracted=Path('dc-bindings.bin').read_bytes()
    blobs,states=dc_recover.restore(extracted,dc.PINS,dc.BUILD)
    data=packet(states)
    need(sha256(data).hexdigest()==dc.BATCH,'recovered descriptor drift')
    work=home/'two-replay'
    work.mkdir()
    (work/'dc_oracle.exe').write_bytes((home/'dc_oracle.exe').read_bytes())
    for name,blob in zip(('vs','packed','ps'),blobs[1:]):
        (work/(name+'.bin')).write_bytes(blob)
    (work/'ready.batch').write_bytes(data)
    # The native verifier also checks eight ordered requests (the same
    # outline in both modes). Derive them from restored inputs, never copy
    # the reference capture into the replay workspace.
    ordered=dc.plan(dc.PINS,dc.BUILD,blobs,False)+dc.plan(dc.PINS,dc.BUILD,blobs,True)
    (work/'ref.batch').write_bytes(packet(ordered))
    native(work,'verify')
    need((work/'ref.batch').read_bytes()==(home/'ref.batch').read_bytes(),'recovered request order')
    need((work/'verify.rgba').read_bytes()==(home/'reference.rgba').read_bytes(),'recovered pixels')
    (work/'ref.batch').write_bytes(packet(ordered[::-1]))
    native(work,'verify',True)
    print('DC_RECOVER sdk_rows=2 roots=1 shaders=3 states=7 unseen=5 hits=8 '
          'equal=32768 different=0 runtime_compiles=0')
    return states


def trial(home):
    pins,solid,wire,reference=produce(home)
    version,family,abi=TARGETS['RDNA4']
    dll=plugin(version)
    lock=json.loads((HERE.parent/'w_lock.json').read_text(encoding='utf8'))
    tools=(amd.tool_digest(soc),amd.tool_digest(dll))
    need([h.hex() for h in tools]==[lock['soc'],lock['plugins'][version]],'compiler pins')
    gpu=amd.Adapter(0x1002,0x7550,'AMD Radeon RX 9070 XT',version,family,int(abi),int(abi))
    context=(sha256(dc.BUILD+b''.join(pins)+amd.tool_digest(lab)).digest(),*tools)
    calls=[]
    def submit(tag,records,known=None):
        directory=home/tag
        directory.mkdir()
        def compile_now(tmp, todo):
            calls.append((tag,len(todo)))
            observed.append(compile_batch(tmp,todo,dll))
        observed=[]
        args=(directory,gpu,context,records,compile_now,known)
        receipt=amd.install(*args)
        need(receipt and amd.install(*args,previous=receipt)==receipt and len(observed)==1,'reuse')
        snapshot=None if known else amd.Owned(tuple(dict.fromkeys(records)),receipt,
                                             directory/(receipt.key+'.psdb'))
        return observed[0],snapshot
    full,_=submit('all',solid+wire)
    observed,_=submit('native',reference[::-1])
    current,owned=submit('startup',solid)
    amd_compat.simulate(owned, gpu, context, solid)
    extra,_=submit('switch',wire,owned)
    need(calls==[('all',7),('native',7),('startup',4),('switch',3)],'ownership')
    for i,part in enumerate(('sources','links','values')):
        print(f'DC_COMPARE {part} full={len(full[i])} reverse={len(full[i]&observed[i])} '
              f'partition={len((current[i]|extra[i])&full[i])} shared={len(current[i]&extra[i])}')
    need(full==observed and not current[0]&extra[0] and
         all(a|b==c for a,b,c in zip(current,extra,full)), 'AMD source/group/value mismatch')
    print('DC_PASS requests=8 states=7 startup=4 extra=3 repeat_compiles=0 '
          'native_equal=1 split_equal=1 adapter=simulated registration=0 game_launch=0')
    # Deliberately reverse the two VS variants. A source SODB alone cannot
    # prove the game already owns compiled results. Use a separate receipt.
    sample=(reference[3],reference[2])
    recovered=recover(home,sample)
    pair,proof=submit('two-owned',sample)
    remainder,_=submit('two-extra',recovered,proof)
    need(calls[4:]==[('two-owned',2),('two-extra',5)] and
         not pair[0]&remainder[0] and
         all(a|b==c for a,b,c in zip(pair,remainder,full)),'recovered AMD coverage')
    print('DC_RECOVER_AMD verified=2 additional=5 repeat=0 union_equal=1 '
          'adapter=simulated registration=0')


if __name__=='__main__':
    need(os.name=='nt' and os.environ.get('GITHUB_ACTIONS')=='true' and
         os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
         Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','CI scratch only')
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        trial(Path(tmp))
    need(not Path(tmp).exists(),'scratch cleanup')
