"""Identify the guarded programs in three x64 DLLs. Only emit metadata in Windows CI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2]
EXPECTED={
    'Surface': (69468,'14fb1e877a5ba259445c32fb12fc098549a5bb7ae7148403321b3ba4c85dbd3c'),
    'Apply': (78880,'2ee20abaf9370968b29db18da3530993a58c9727cc3e33bcfb887228e2fe923d'),
    'Scene': (121200,'c4fc0172d0aa728767023a4740fc9b1312f2d3d7c73baf589731e32e4ba35a36'),
}
PINS={
    '220':('ad0e36ff6a0ab158e46c557c46843413590fe635',425753596,
           '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c',
           'a1dead345833cf88cc65ba1d5e780b1956ed46865e78f105be1dcfc1de8a6bd4'),
    '222':('63312fbb6eed0e4ce8f803119dc171c88f5ac9be',392057798,
           '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759',
           '55b94fa4fd2169576a98a8f333426c404673ed09457b869e372a6688e8a0511b'),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def identify(data):
    offsets={}
    pos=0
    while True:
        p=data.find(b'DXBC',pos)
        if p<0:
            break
        pos=p+4
        if p+28>len(data):
            continue
        size=struct.unpack_from('<I',data,p+24)[0]
        for key,(length,digest) in EXPECTED.items():
            if size==length and sha(data[p:p+size])==digest:
                check(key not in offsets,'ambiguous '+key)
                offsets[key]=p
    check(offsets.keys()==EXPECTED.keys(),'missing verified entry')
    return dict(module=sha(data),offsets=offsets,dxbc=EXPECTED)


def verify_candidate(path):
    record=identify(path.read_bytes())
    check(record['module'] not in [v[3] for v in PINS.values()],'stale build')
    git=subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=ROOT).strip()
    check(os.environ.get('GITHUB_SHA',git)==git,'wrong checkout')
    print('GUARD_DLL',json.dumps(dict(source=git,tool=sha(Path(__file__).read_bytes()),**record)))


def replay(out):
    import numpy as np
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from edge_vk223 import _runner,_compile,source,run
    from halo223 import scenes,ydiff
    import csv,re
    from control223 import make
    report=dict(tool=sha(Path(__file__).read_bytes()),runs={},repeats=2)
    pinned={}
    for version,(commit,size,digest,binary) in PINS.items():
        package=Path(os.environ['LEMMY_'+version+'_ZIP'])
        with package.open('rb') as f:
            check(package.stat().st_size==size and hashlib.file_digest(f,'sha256').hexdigest()==digest,'archive')
            with zipfile.ZipFile(f) as z:
                dll=z.read('OptiScaler.dll')
        check(sha(dll)==binary,'wrong module')
        info=identify(dll)
        p='OptiScaler/dlssnr/amd/GoruntuKoruma.h'
        raw=subprocess.check_output(['git','show',commit+':'+p],cwd=ROOT).decode()
        body,=re.findall(r'inline constexpr char GoruntuKorumaShader\[\] =\s*R"\((.*?)\)";',raw,re.S)
        guard=''.join(re.split(r'\)"\s+R"\(',body))
        check(guard==source(),'changed program')
        pinned[version]={key:dll[offset:offset+EXPECTED[key][0]] for key,offset in info['offsets'].items()}
        report[version]=dict(source=commit,package=digest,hlsl=sha(guard.encode()),**info)
    check(pinned['220']==pinned['222'],'different shaders')
    report['candidate']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    _,exe,runner=_runner()
    report.update(runner=runner,numpy=np.__version__)
    rows=[]
    # 744 positives and 168 distinct clean frames, same SDR surface and Sade flag.
    inputs=[(tag,f,u) for tag,f,c,u,m,d in scenes(92317,'sdr8') if m.any()]
    inputs.extend((name+'-'+str(t),f,u) for name,t,f,u in make())
    check(len(inputs)==912,'coverage')
    for entry in ('Surface','Apply'):
        for start in range(0,len(inputs),96):
            block=inputs[start:start+96]
            labels,frames,answers=zip(*block)
            f,u=np.stack(frames),np.stack(answers)
            n,h,w,_=f.shape
            if entry=='Surface':
                params=struct.pack('<12I',w,h,w,h,0,0,0,0,2,0,0,0)
            else:
                params=struct.pack('<4I4f4I',w,h,(w+15)//16,(h+15)//16,0,0,0,.1,128|2048,0,16,0)
            def direct(code):
                name,spv=_compile(code,entry,True)
                payload=struct.pack('<5I',w,h,n,0,len(spv)//4)+params+spv+np.stack((f,u),axis=1).tobytes()
                result=subprocess.run([exe,name],input=payload,capture_output=True,check=True)
                text=result.stderr.decode().strip()
                check(text and not re.search('VUID-|SYNC-HAZARD|Validation Error',text),'Vulkan')
                report['device']=text
                return np.frombuffer(result.stdout,'<f4').reshape(f.shape)
            verified=[]
            for label in ('220','222','HLSL'):
                def once():
                    if label=='HLSL':
                        return run(f,u,entry=entry,shader='hlsl')
                    return direct(pinned[label][entry])
                result=once()
                check(np.isfinite(result).all() and result.tobytes()==once().tobytes(),'repeat')
                check(result[...,3].tobytes()==u[...,3].tobytes(),'alpha')
                verified.append(result)
            first,second,candidate=verified
            check(first.tobytes()==second.tobytes(),'different package images')
            for i,label in enumerate(labels):
                rows.append([entry,start+i,label,sha(f[i].tobytes()+u[i].tobytes()),
                             sha(first[i].tobytes()),sha(second[i].tobytes()),sha(candidate[i].tobytes()),
                             float(abs(ydiff(candidate[i],second[i])).max()),int(np.any(candidate[i]!=second[i],axis=2).sum())])
    out.mkdir(exist_ok=True,parents=True)
    with (out/'pixels.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('entry frame label input_sha256 R20_DXBC R22_DXBC common_HLSL max_Y_difference pixels_different'.split())
        w.writerows(rows)
    report.update(pairs=len(rows),csv=sha((out/'pixels.csv').read_bytes()))
    for entry in ('Surface','Apply'):
        seq=[row for row in rows if row[0]==entry]
        report['runs'][entry]=dict(pairs=len(seq),max_HLSL_DXBC=max(x[-2] for x in seq),
                                    unequal_HLSL_DXBC=sum(x[-1]>0 for x in seq))
    (out/'pixels.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Identical release DXBC outputs',report['runs'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--check-dll',type=Path)
    group.add_argument('--replay',type=Path)
    args=p.parse_args()
    if args.check_dll:
        verify_candidate(args.check_dll)
    else:
        replay(args.replay)
