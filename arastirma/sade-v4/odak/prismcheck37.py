"""Check the frozen PRISM37 score against an independent scalar C++ reading of full RGB8."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import tempfile
import numpy as np

D=Path(__file__).resolve().parent
FIELDS=('absolute','squared','chroma','movement','away','toward','cross','tv','common3',
        'stable','new','safe','added')
MEANS=('mae','rms','chroma','temporal','away')
DEPEND=('prismcheck37.py','prismcheck37.cpp','test_prismcheck37.py')

def digest(raw):return sha256(raw).hexdigest()

def check(ok,why):
    if not ok:raise ValueError(why)

def file_hash(path):
    h=sha256()
    with path.open('rb')as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()

def compile_check(work):
    exe=Path(work)/'compare'
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-O2',D/'prismcheck37.cpp','-o',exe],check=True)
    return exe

def invoke(exe,path,shape,fps,case_id,mirror,xyz):
    methods,cases,arms,length,h,w,c=shape
    n=len(xyz)
    check(xyz.dtype==np.dtype('<i4') and xyz.shape==(n,3) and arms==2 and c==3,'layout')
    args=(w,h,length,fps,cases,case_id,methods,int(mirror),n)
    process=subprocess.run([exe,path,*map(str,args)],input=xyz.tobytes(),capture_output=True,check=True)
    raw,log=process.stdout,process.stderr.decode('ascii').splitlines()
    check(len(log)==methods and len(raw)==n*(24+36*methods),'C++ output shape')
    return raw,log

def compare(raw,log,xyz,names,row):
    n=len(xyz)
    check(row['n']==n and row['address_sha256']==digest(xyz.tobytes()) and
          row['screen_sha256']==digest(raw[:24*n]),'address or projection')
    check(len(raw)==n*(24+36*len(names)),'aligned output length')
    err=0.
    for j,(name,line) in enumerate(zip(names,log,strict=True)):
        offset=n*(24+36*j)
        check(row['sha'][name]==digest(raw[offset:offset+36*n]),name+' aligned pair')
        vals=line.split()
        check(len(vals)==5+len(FIELDS)*6+len(MEANS) and vals[0]=='PC37','C++ log')
        check(list(map(int,vals[1:5]))==[j,n,row['halo']['patches'],row['peaks'][name]['worst_step']['pixel']['delta']],
              name+' order, size or peak')
        r=row['scores'][name]['all']
        jumps=row['jumps'][name]['scene']['colour']
        halo=row['halo']['stats'][name]
        for i,k in enumerate(FIELDS):
            v=list(map(int,vals[5+6*i:11+6*i]))
            series=(r[k] if i<9 else jumps[k] if i<11 else halo['stable' if k=='safe' else 'added'])
            check(v==([0] if 3<=i<11 else [])+series,name+' '+k+' per age')
        for k,u in zip(MEANS,vals[-len(MEANS):],strict=True):
            diff=abs(float(u)-row['means'][name][k])
            check(math.isfinite(diff) and diff<1e-10,name+' '+k+' mean')
            err=max(err,diff)
    return dict(n=n,max_abs=err,log=log)

def read_pin(path,pin):
    raw=path.read_bytes()
    check(digest(raw)==pin,str(path))
    return json.loads(raw)

def audit(root,prep_pin,record_pin,score,score_pin):
    import prismrun37 as runner
    import prism37 as scene
    capture=read_pin(root/'run.json',record_pin)
    doc=read_pin(score,score_pin)
    check(capture==runner.verify(root,prep_pin,record_pin),'capture verification')
    check(doc['scope']=='PRISM37' and doc['record_sha256']==record_pin and
          doc['prepared_sha256']==prep_pin and doc['strength']==3. and doc['version']==3 and
          doc['frames']==3648 and doc['calls']==3840,'PRISM37 identity')
    check(all(doc[k]==capture[k] for k in ('methods','names','manifest_sha256','candidate','files')),'method identity')
    names=doc['names']
    check(names==['V3','mast',doc['candidate']] and len(set(names))==3,'method order')
    ids={k:file_hash(D/k)for k in DEPEND}
    check(all(capture['sources'].get(k)==v for k,v in ids.items()),'scalar verifier not frozen')
    result={}
    with tempfile.TemporaryDirectory() as tmp:
        exe=compile_check(tmp)
        exe_pin=file_hash(exe)
        for net in ('base','alt'):
            for fps in (30,60):
                path=root/(net+str(fps)+'.bin')
                expected=capture['files'][net][str(fps)]['trace']
                check(file_hash(path)==expected,'trace identity')
                for idx,case in enumerate(scene.cases(fps)):
                    key=f'{net}/{fps}/{case}'
                    xyz=scene.coordinates(fps,case)
                    check(len(xyz)>1000,'insufficient centres')
                    raw,log=invoke(exe,path,runner.shape(fps),fps,idx,case.startswith('mirror/'),xyz)
                    result[key]=compare(raw,log,xyz,names,doc['records'][key])
                check(file_hash(path)==expected,'trace changed')
        check(file_hash(exe)==exe_pin,'checker changed')
    check(len(result)==32 and tuple(result)==tuple(doc['records']),'case coverage')
    check(file_hash(root/'run.json')==record_pin and file_hash(score)==score_pin,'records changed')
    return dict(record_sha256=record_pin,score_sha256=score_pin,prepared_sha256=prep_pin,
                compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
                executable=exe_pin,sources=ids,names=names,records=result,
                max_abs=max(z['max_abs'] for z in result.values()))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('prepared_sha')
    ap.add_argument('record_sha')
    ap.add_argument('score',type=Path)
    ap.add_argument('score_sha')
    ap.add_argument('target',type=Path)
    a=ap.parse_args()
    out=audit(a.root,a.prepared_sha,a.record_sha,a.score,a.score_sha)
    data=(json.dumps(out,indent=2,allow_nan=False)+'\n').encode()
    with a.target.open('xb')as stream:stream.write(data)
    print('verified',out['max_abs'],digest(data))
