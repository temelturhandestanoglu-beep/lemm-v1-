"""Resolve matched hardware snapshots in source coordinates. No automatic game approval."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np

from halo223 import sha, score, ydiff
from fps import measure223 as fps


def check(value,why):
    if not value:
        raise ValueError(why)


def same_fields(a,b):
    # JSON true and false are not numeric IDs, epochs or effective settings.
    return a==b and all(type(a[k]) is type(b[k]) for k in b)


def asset(folder,entry,used_files=None):
    path=folder/entry['file']
    check(path.resolve().parent==folder.resolve() and path.suffix=='.npy','expected local .npy')
    with path.open('rb') as data:
        if used_files is not None:
            # Match file identity, not content. Independent deterministic A/A
            # captures must be byte equal but cannot reuse a file or hard link.
            info=os.fstat(data.fileno())
            file_id=(info.st_dev,info.st_ino)
            check(info.st_ino and file_id not in used_files,'missing or reused image file identity')
            used_files.add(file_id)
        import hashlib
        check(hashlib.file_digest(data,'sha256').hexdigest()==entry['sha256'],'invalid image digest')
        data.seek(0)
        a=np.load(data,allow_pickle=False)
        check(data.read(1)==b'','trailing image bytes')
    return a


def inspect(plan,folder):
    settings=plan['settings']
    fps.plan(settings)
    check(settings['study']=='total','R0/K3 pair required')
    ctx=settings['context']
    check(ctx['transfer'] in ('SDR8','SDR10','linear709'),'unknown transfer')
    check(plan['reference'] in ('exact','mask'),'unknown target')
    check(settings['halo']!='off','protection disabled')
    check(type(plan['first']) is int and plan['first']>=0 and type(plan['count']) is int and
          plan['frames'] and len(plan['frames'])==plan['count']>=2,'incomplete sequence')
    stage=plan['frames'][0]['geometry']['stage']
    check(stage in ('Surface','Apply','pre-SR','post-SR','Present'),'unsupported stage')
    exact=plan['reference']=='exact'
    ids,files=set(),set()
    changed=False
    reports=[]
    for n,row in enumerate(plan['frames'],start=plan['first']):
        f=row['geometry']
        check(type(f['frame']) is int and f['frame']==n and f['stage']==stage,
              'wrong source ID or stage')
        check(f['center']==.5 and f['filter']=='none' and f['transfer']==ctx['transfer'],'unregistered grid')
        check(len(f['jitter'])==2 and np.isfinite(f['jitter']).all() and np.isfinite(f['exposure'])
              and f['exposure']>0 and fps.sha(f['camera_sha256']) and fps.sha(f['input_sha256'])
              and type(f['epoch']) is int and type(f['reset']) is bool,'unmatched source')
        w,h=f['size']
        left,top,width,height=f['active']
        check(all(type(x) is int for x in f['size']+f['active']) and 0<=left<left+width<=w
              and 0<=top<top+height<=h,'invalid extent')
        active=np.zeros((h,w),bool)
        active[top:top+height,left:left+width]=True
        def matched(name):
            v=row[name]
            check(same_fields(v['geometry'],f),'mixed time, history or grid')
            a=asset(folder,v,None if name=='mask' else files)
            if name=='mask':
                check(a.dtype==np.bool_ and a.shape==active.shape and a.any() and not a[~active].any(),
                      'bad or empty mask')
            else:
                check(a.dtype==np.dtype('<f4') and a.shape==(h,w,4) and np.isfinite(a).all(),'invalid RGBA')
                if f['transfer']!='linear709':
                    check(a[active].min()>=0 and a[active].max()<=1,'SDR out of range')
            return a
        m=matched('mask')
        images={}
        for key in ('B','B2','K','K2'):
            v=row[key]
            old=key.startswith('B')
            check(v['source']==(fps.BASE if old else settings['candidate_sha']) and
                  v['dll']==(fps.DLL if old else settings['candidate_dll_sha256']) and
                  v['runtime']==(fps.RUNTIME if old else settings['candidate_runtime_sha256']),'wrong code')
            check(v['variant']==('R0' if old else 'K3') and v['route'] in fps.FLAGS[settings['halo']] and
                  v['route']==row['B']['route'] and v['executed'] is True and v['real'] is True and
                  v['model_fallback'] is False and same_fields(v['effective'],ctx),'wrong path, power, network or frame')
            check(type(v['source_id']) is int and v['source_id']==n and
                  type(v['result_id']) is int and v['result_id']>0 and
                  (key,v['result_id']) not in ids,'repeated result')
            ids.add((key,v['result_id']))
            images[key]=matched(key)
        b,k=images['B'],images['K']
        # Header layout or storage order can differ even for stale, identical pixels.
        changed=changed or b.tobytes()!=k.tobytes()
        check(b.tobytes()==images['B2'].tobytes() and k.tobytes()==images['K2'].tobytes(),'A/A not exact')
        check(b[...,3].tobytes()==k[...,3].tobytes() and b[~m].tobytes()==k[~m].tobytes(),
              'alpha, padding or protected background changed')
        if not exact:
            # A marked region alone provides no desired brightness.
            err=ydiff(k,b)[m]
            r={'brighter':float(np.maximum(err,0).sum()),'darker':float(np.maximum(-err,0).sum())}
        else:
            c,u=matched('C'),matched('U')
            check(row['C']['independent'] is True and row['C']['role']=='clean-pair','missing clean target')
            check(c[...,3].tobytes()==u[...,3].tobytes() and not np.array_equal(c[m],u[m]),'no positive target')
            d=asset(folder,row['distance'])
            check(same_fields(row['distance']['geometry'],f) and d.shape==m.shape and d.dtype==np.float32 and
                  np.isfinite(d).all() and (d[m]<0).any() and (d[m]>=0).any(),'both sides required')
            r=score(c,u,b,k,m,d)
            check(r['UH']>0 and r['UD']==0,'expected an additive brightness input')
            if r['BH']==0 and not np.array_equal(k,c): r['accepted']=0
        reports.append(dict(frame=n,**r))
    check(changed,'identical or stale candidate sequence')
    failed=exact and any(not x['accepted'] for x in reports)
    return dict(tool=sha(Path(__file__).read_bytes()),rows=reports,owner_approved=None,
                status='KALDI' if failed else 'BELİRSİZ',
                quantitative=bool(exact and not failed and any(x['BH']>0 for x in reports)))


def controls():
    from fps.test_measure223 import config
    with tempfile.TemporaryDirectory() as scratch:
        folder=Path(scratch)
        cfg=config()
        cfg['context'].update(hardware=False,transfer='SDR8')
        cfg['halo']='bright'
        plan=dict(settings=cfg,reference='exact',frames=[],first=0,count=2)
        m=np.zeros((5,7),bool)
        m[1:4,2:5]=True
        d=np.indices(m.shape)[1].astype('f')-3
        c=np.full((5,7,4),.1,'f')
        for n in range(2):
            geom=dict(frame=n,stage='Surface',center=.5,filter='none',transfer='SDR8',
                      jitter=[0,0],exposure=1.,camera_sha256='a'*64,input_sha256='b'*64,
                      epoch=1,reset=n==0,size=[7,5],active=[1,1,5,3])
            row=dict(geometry=geom)
            u=c.copy()
            u[m,:3]+=.5
            for tag,arr in zip(('mask','distance','U','C','B','B2','K','K2'),(m,d,u,c,u,u,c,c)):
                p=folder/f'{n}-{tag}.npy'
                np.save(p,arr)
                old=tag.startswith('B')
                row[tag]=dict(file=p.name,sha256=sha(p.read_bytes()),geometry=deepcopy(geom),independent=True,
                              role='clean-pair',source=fps.BASE if old else cfg['candidate_sha'],
                              dll=fps.DLL if old else cfg['candidate_dll_sha256'],
                              runtime=fps.RUNTIME if old else cfg['candidate_runtime_sha256'],
                              route='bright',real=True,executed=True,variant='R0' if old else 'K3',
                              effective=deepcopy(cfg['context']),source_id=n,result_id=n+1,model_fallback=False)
            plan['frames'].append(row)
        assert inspect(plan,folder)['quantitative']
        only=deepcopy(plan)
        only['reference']='mask'
        assert all('GB' not in r for r in inspect(only,folder)['rows'])
        alias=folder/'repeat.npy'
        alias.hardlink_to(folder/'1-K.npy')
        problems=[('geometry',dict(frame=True)),('K',dict(source_id=True)),
                  ('K2',dict(file=alias.name)),('C',dict(file='1-K.npy')),('U',dict(file='1-B.npy')),
                  ('K2',dict(file='./1-K.npy')),('B2',dict(file='./1-B.npy')),('C',dict(file='0-C.npy')),
                  ('K',dict(effective=dict(cfg['context'],real_depth=0))),
                  ('B',dict(geometry=dict(plan['frames'][1]['geometry'],frame=True))),
                  ('geometry',dict(frame=0)),('K',dict(source=fps.BASE)),('K',dict(dll=fps.DLL)),
                  ('K',dict(result_id=1)),('K',dict(model_fallback=True)),('K',dict(executed=False)),
                  ('K',dict(route='off')),('K',dict(real=False)),('K',dict(sha256='f'*64)),
                  ('K',dict(file='0-K.npy')),('K2',dict(source_id=0)),('C',dict(independent=False)),
                  ('K',dict(effective=dict(cfg['context'],power=3))),('K',dict(effective=dict(cfg['context'],model='Small')))]
        rejected=0
        def reject(bad):
            nonlocal rejected
            try:
                inspect(bad,folder)
            except ValueError:
                rejected+=1
                return
            raise AssertionError('bad data accepted')
        for key,delta in problems:
            q=deepcopy(plan)
            q['frames'][1][key].update(delta)
            reject(q)
        # The whole sequence, including every asset, must share a stage.
        for negative in (True,False):
            q=deepcopy(plan)
            if negative:
                q['first']=-2
            for i,row in enumerate(q['frames']):
                if negative:
                    row['geometry']['frame']=i-2
                elif i:
                    row['geometry']['stage']='pre-SR'
                for key in ('mask','distance','U','C','B','B2','K','K2'):
                    row[key]['geometry']=deepcopy(row['geometry'])
                    row[key]['source_id']=row['geometry']['frame']
            reject(q)
        def substitute(row,name,pixels):
            p=folder/f'check-{name}.npy'
            np.save(p,pixels)
            row[name].update(file=p.name,sha256=sha(p.read_bytes()))
        for pixels in (c.copy(),u.copy()):
            q=deepcopy(plan)
            pixels[1:4,2,:3]=0
            substitute(q['frames'][0],'U',pixels)
            reject(q)
        # Move 4% of the earlier bright error to the opposite side of the
        # contour inside M. A nominal 96% gain cannot excuse the new stripe.
        q=deepcopy(plan)
        before,after=c.copy(),c.copy()
        before[1:4,2,:3]+=.5
        after[1:4,4,:3]+=.02
        for name in ('U','B','B2','K','K2'):
            substitute(q['frames'][0],name,after if name.startswith('K') else before)
        result=inspect(q,folder)
        sample=result['rows'][0]
        assert sample['GB']>95 and sample['new_light']==sample['clean_to_error']==3 and not sample['accepted']
        assert result['status']=='KALDI' and not result['quantitative']
        # Repack the very same pixels with a different .npy layout.
        q=deepcopy(only)
        for row in q['frames']:
            for k in ('K','K2'):
                p=folder/f"stale-{row[k]['file']}"
                np.save(p,np.asfortranarray(u))
                row[k].update(file=p.name,sha256=sha(p.read_bytes()))
                assert row[k]['sha256']!=row['B']['sha256']
        reject(q)
        q=deepcopy(plan)
        q['frames'].pop()
        reject(q)
        for key,a in [('mask',np.zeros_like(m)),('C',c*np.nan),('U',np.full_like(c,np.inf)),('C',c[1:])]:
            q=deepcopy(plan)
            p=folder/'bad.npy'
            np.save(p,a)
            q['frames'][0][key].update(file=p.name,sha256=sha(p.read_bytes()))
            reject(q)
        q=deepcopy(plan)
        for row in q['frames']:
            for k in ('K','K2'):
                row[k]['sha256']=row['B']['sha256']
                (folder/row[k]['file']).write_bytes((folder/row['B']['file']).read_bytes())
        reject(q)
        assert rejected==len(problems)+11
        print('PASS exact controls, no percentages for masks alone,',rejected,
              'invalid capture sets rejected, 96% gain with a new stripe rejected')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('manifest',type=Path,nargs='?')
    args=cli.parse_args()
    if not args.manifest:
        controls()
    else:
        plan=json.loads(args.manifest.read_text(encoding='utf8'))
        check(plan['settings']['context']['hardware'] is True,'physical capture missing')
        result=inspect(plan,args.manifest.parent)
        print(json.dumps(result,allow_nan=False,ensure_ascii=False,default=lambda x:x.item()))
        sys.exit(1 if result['status']=='KALDI' else 2)
