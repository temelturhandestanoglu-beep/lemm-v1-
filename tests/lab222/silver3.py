"""Archived standard Silver V3 3.00 with 1.00 and 2.00 controls. The two ZIP hashes pin every internal record.

Do not conflate the archive's network runs with the Surface-only replay here.
No Optimized model, no game and no repeat inference.
"""
import csv
import json
from pathlib import Path
import subprocess
import sys
import types
from zipfile import ZipFile

import numpy as np

from silver223 import BLOCKS, FIXTURE
from halo223 import BASE, program, run, sha, ydiff


def captures(folder):
    fixture = subprocess.check_output(['git','show',BLOCKS+':'+FIXTURE],cwd=BASE)
    helper = types.ModuleType('silver_reference')
    helper.__file__ = str(BASE/FIXTURE)
    exec(compile(fixture,FIXTURE,'exec'),helper.__dict__)
    controls = dict(helper.scenes(folder))  # original complete archive + g2 checks
    report = dict(source=BLOCKS,head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip(),
                  helper=sha(fixture),tool=sha(Path(__file__).read_bytes()),
                  weights=helper.SILVER,pair=helper.PAIR,archives={},clips={},surface={})
    per_clip = {}
    for case,ident,pin,_,_ in helper.CASES:
        path = folder/f'{ident}.zip'
        helper.check(sha(path.read_bytes())==pin,'archive changed')
        with ZipFile(path) as z:
            docs = [json.loads(z.read(k+'/record.json')) for k in 'ab']
            report['archives'][str(ident)] = pin
            for mode in ['g3','n3','f3','g1','f1','f2']:
                tag = case+'-'+mode
                if case=='cool' and not mode.startswith('g'):
                    helper.check(all(mode+part not in d['blocks'] for d in docs for part in ['s','b']),'unexpected extra clip')
                    report['clips'][tag] = 'absent'
                    continue
                depth = mode!='n3'
                bound = depth and mode!='g1'
                outputs = []
                record = {}
                for scene in ['stripe','bare']:
                    key = mode+scene[0]
                    job = ['v3', mode[1], scene, 'normal' if depth else 'none',
                           'full' if mode.startswith('f') else 'gain', key]
                    f = list(helper.planes(case, scene=='stripe'))
                    raw = z.read('a/'+key+'.rgba')
                    encoded = np.frombuffer(raw,'u1').reshape(8,320,320,4)
                    for doc in docs:
                        helper.check(doc['model']=='silver' and doc['weights']==helper.SILVER and
                                     doc['pair']==helper.PAIR and job in doc['jobs'], 'model, V3 or power')
                        r = doc['blocks'][key]
                        helper.check(r['rgba_sha256']==sha(raw),'whole clip')
                        helper.check(r['frame_sha256']==[sha(a.tobytes()) for a in encoded],'frame mismatch')
                        expected = [dict(t=t,present=int(depth),bound=int(bound),used=int(bound and t>0),
                                         path=1+int(t>0) if bound else 0) for t in range(8)]
                        helper.check(r['guide']==expected,'guide path')
                        planes = [x[2].tobytes() if depth else b'' for x in f]
                        helper.check(r['depth_frame_sha256']==[sha(x) if depth else None for x in planes]
                                     and r['depth_sha256']==sha(b''.join(planes)), 'depth replay')
                        helper.check(len(r['measurements'])==8,'frame count')
                        for t,(a,m) in enumerate(zip(encoded,r['measurements'])):
                            changed = int(np.any(a[...,:3]!=f[t][0][...,:3],axis=2).sum())
                            want = [t,1+(t==0),153*(1+(t==0)),t,changed,int(a[...,0].min()),int(a[...,0].max())]
                            helper.check(m==want and np.all(a[...,3]==255),'network schedule or source')
                    outputs.extend(helper.fp(encoded))
                    record[key] = dict(job=job,rgba=sha(raw),depth=r['depth_sha256'],guide=r['guide'])
                report['clips'][tag] = record
                per_clip[tag] = np.stack(outputs)
    return controls,per_clip,report


def measure(folder,out):
    controls,clips,report = captures(folder)
    rows = []
    grid_y,grid_x = np.indices((320,320))
    for tag,u in clips.items():
        case = tag.split('-')[0]
        clips2 = [controls['silver_'+case+'_'+s] for s in ['stripe','bare']]
        f,baseline = [np.stack([v[j] for clip in clips2 for v in clip]) for j in [2,3]]
        values = {'input':u}
        for lab,shader in [('release','dxbc'),('source','hlsl')]+[(v,program(v)) for v in 'ABC']:
            meta = {}
            result = run(f,u,shader=shader,metadata=meta,fp16=True)
            if result.tobytes()!=run(f,u,shader=shader,fp16=True).tobytes() or not np.array_equal(result[...,3],u[...,3]):
                raise ValueError('repeat or alpha')
            values[lab] = result
            report['surface'][tag+'-'+lab] = meta
        report['clips'][tag]['source_dxbc_diff_pixels'] = int(np.any(values['release']!=values['source'],axis=3).sum())
        for t in range(8):
            x = grid_x - 32 - 8*t
            side = (grid_y>=21)&(grid_y<300)
            masks = dict(before=(x>=-16)&(x<0)&side,after=(x>=24)&(x<40)&side,
                         stripe=(x>=0)&(x<24)&side,control=clips2[0][t][7],revealed=clips2[0][t][6])
            for roi,m in masks.items():
                if not m.any():
                    continue
                for lab,result in values.items():
                    a = result[t]
                    change = ydiff(a,values['release'][t])[m]
                    row = dict(clip=tag,frame=t,region=roi,path=lab,pixels=int(m.sum()),
                               changed=int(np.any(a[m]!=values['release'][t][m],axis=1).sum()),
                               brighter=int((change>0).sum()),darker=int((change<0).sum()),
                               peak_change=abs(change).max(),wall_H=None,wall_D=None,wall_peak=None,
                               input_vs_g2=int(np.any(u[t][m]!=baseline[t][m],axis=1).sum()),
                               input_vs_g3=int(np.any(u[t][m]!=clips[case+'-g3'][t][m],axis=1).sum()))
                    if roi!='stripe':
                        e = ydiff(a,u[t+8])[m]
                        row.update(wall_H=np.maximum(e,0).sum(),wall_D=np.maximum(-e,0).sum(),wall_peak=abs(e).max())
                    rows.append(row)
        print(tag,len(rows),flush=True)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'silver3.csv').open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report['csv'] = sha((out/'silver3.csv').read_bytes())
    (out/'silver3.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    measure(Path(sys.argv[1]), Path(sys.argv[2]))
