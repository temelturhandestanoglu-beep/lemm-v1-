"""Combine matched controls and record every reason for rejecting a candidate."""
import hashlib, json, sys, subprocess
from pathlib import Path
from series import groups
from replay import replay

D=Path(__file__).resolve().parent
E=D/'evidence'
ROOT=D.parents[2]
phases=['centre','fit','grad','mix']
labels=['Odak','Uyum','Türev','Birleşim']
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(name):return json.loads((E/(name+'.json')).read_text())
def write(name,data):
    (E/(name+'.json')).write_text(json.dumps(data,indent=1,ensure_ascii=False,allow_nan=False)+'\n')

def summarize(motion,blind,phases=phases,labels=labels,transfer=None,*,rejections=None):
    summary=[]
    archive={}
    if transfer is None:
        transfer=read('transfer')
        assert transfer['names']==blind['names']
        assert transfer['control_values_checked']==2398
        for path,digest in transfer['local_sha256'].items():assert sha(D/path)==digest
    else:
        assert transfer['names']==['V3','shield','arc',*blind['names'][2:]]
        assert transfer['matched']==3578
        for path,digest in transfer['inputs'].items():assert sha(D/path)==digest
    assert transfer['normal']['cases']==transfer['isolated']['cases']==2304
    assert transfer['transitions_per_mode']==dict(hue=221184,empty=442368)
    for phase,label in zip(phases,labels,strict=True):
        post='' if phase=='centre' else '_'+phase
        model='joint' if phase=='jointfit' else 'null' if phase=='nullspace' else phase if post else ''
        lines=read('lines'+post)
        stills=read('stills'+post)
        parity=read('parity'+post)
        cost=read('cost-'+phase)
        names=groups[phase][1].split()
        controls=['V3','shield']
        candidates=[v for v in names if v not in controls]
        assert lines['names']==controls+candidates
        assert parity['sha256']['candidate']==lines['sha256']['candidate']==sha(D/(model+'model.py'))
        assert parity['sha256']['shader']==sha(D/(model+'shader.py'))
        specific='joint' if phase=='jointfit' else 'null' if phase=='nullspace' else phase if phase in ('orchard','bough','glade','crown','grove','lock','support','spectrum','gap','tonal','flow','band','echo','residual','recovery','opening','invariant') else ''
        for k,p in [('test',specific+'parity.py'),('runner','parity.cpp')]:
            assert parity['sha256'][k]==sha(D/p)
        assert lines['groups']['normal']['n']==lines['groups']['isolated']['n']==192
        assert list(parity['results'])==candidates
        for name in controls:
            if phase!=phases[0]:
                assert archive[name]==stills['test'][name]
                for code in ('raw','fp16_rgb8'):
                    for ref in ('hue','empty'):
                        a=lines['groups']['normal'][code][ref]
                        b=baseline['groups']['normal'][code][ref]
                        for k in ('step','step_worse','new_over1','new_peak'):assert a[k][:2]==b[k][:2]
            else:
                archive[name]=stills['test'][name]
                baseline=lines
        for name in (controls if phase==phases[0] else [])+candidates:
            i=lines['names'].index(name)
            j=blind['names'].index(name)
            t=transfer['names'].index(name)
            s=stills['test'][name]
            assert s['tiles']==288 and s['count']==3359232
            wire=lines['groups']['normal']['fp16_rgb8']
            surface=lines['terrain']['32/2']['fp16_rgb8']['empty']
            assert wire['hue']['n']==18432 and wire['empty']['n']==36864 and surface['stable']==5750
            def row(key,metric):return motion['scores'][key][name][metric]
            def avg(key,metric):return row(key,metric)['avg']
            def bad(key,metric):return row(key,metric)['V3']['worse']
            blind8=blind['overall']['fp16_rgb8']
            source=cost[name.lower()]
            counts=source['perf']
            raw=diff=None
            if name in candidates:
                actual=parity['results'][name]
                assert source['source']==actual['clean']
                slots=actual['slots']
                assert len(slots)==2 and sum(z['channels'] for z in slots)==1337976
                raw=max(z['max_rgb8'] for z in slots)
                diff=sum(z['fp16']['rounded_rgb8_changed'] for z in slots)
                assert parity['limit_rgb8']==.0001
                violations=sum(s['over_limit'] for s in slots)
                assert (raw>.0001)==(violations>0)
                if raw>.0001:
                    if rejections is None:raise AssertionError(f'{name} CPU/Vulkan parity rejected')
                    rejections[name]['parity/slots/over_limit']=violations
            summary.append(dict(name=name,series=label if name in candidates else ('Eksen' if name=='shield' else 'V3'),
              n3=s['N3'],n1=s['N1'],darkColor=s['color'],horizontal=s['horizontal'],darkChroma=s['dark_chroma'],
              tilesWorse=s['worse'],hueNew=wire['hue']['new_over1'][i],emptyNew=wire['empty']['new_over1'][i],
              hueWorse=wire['hue']['step_worse'][i],surfaceNew=surface['new_over1'][i],
              flatTrail=avg('dark','trail'),flatFluct=avg('dark','fluct'),flatWorse=bad('dark','fluct'),
              textureTrail=avg('dark_walk','first6'),textureFluct=avg('dark_walk','temporal'),
              wallTrail=avg('hue','trail'),wallFluct=avg('hue','fluct'),light=avg('light18','first6'),
              blindTrail=blind8['trail']['avg'][j],blindFluct=blind8['fluct']['avg'][j],
              blindWorse=blind8['fluct']['worse'][j],blindSteps=blind8['new_step']['total'][j],
              transferHue=transfer['normal']['fp16_rgb8/hue']['new_over1'][t],
              transferEmpty=transfer['normal']['fp16_rgb8/empty']['new_over1'][t],
              transferWorse=transfer['normal']['fp16_rgb8/hue']['step_worse'][t],
              math=counts['math'],reads=counts['image_reads'],writes=counts['image_writes'],barriers=counts['barriers'],
              rawMax=raw,roundedDiff=diff))
    assert len(summary)==2+sum(len(set(groups[k][1].split())-{'shield'})for k in phases) and [v['name'] for v in summary]==blind['names']
    return summary

def defects(motion,blind,phases=phases,transfer=None):
    out={}
    if transfer is None:transfer=read("transfer")
    for phase in phases:
        post='' if phase=='centre' else '_'+phase
        cost=read('cost-'+phase)
        lines=read('lines'+post)
        stills=read('stills'+post)
        for name in lines['names'][2:]:
            i=lines['names'].index(name)
            j=blind['names'].index(name)
            t=transfer['names'].index(name)
            errors=out[name]={}
            def log(k,n):
                if n:errors[k]=n
            for key in ['clean','fault']:log('static/'+key,cost[name][key+'_failures'])
            for subset in ['fit','test']:
                row=stills[subset][name]
                for k,v in row['higher'].items():log(subset+'/'+k,v)
                for k in ('worse','clip','clip8'):log(subset+'/'+k,row[k])
            for mode in ('normal','isolated'):
                for code,v in lines['groups'][mode].items():
                    if code=='n': continue
                    for kind,a in v.items():
                        for k in ('new_over1','step_worse','last_worse'):
                            log('/'.join([mode,code,kind,k]),a[k][i])
            for key,v in lines['terrain'].items():
                for code,r in v.items():
                    for kind,a in r.items(): log('/'.join(['terrain',key,code,kind]),a['new_over1'][i])
            for key,columns in [('dark','trail fluct control chroma'),('hue','trail fluct control chroma'),
                ('dark_walk','first6 temporal away'),('tint_walk','first6 temporal'),('light18','first6 age2'),
                ('flash5','age3'),('effects','near2'),('pan','temporal stop'),('intact','control'),('spill','rmse')]:
                for col in columns.split():log(key+'/'+col,motion['scores'][key][name][col]['V3']['worse'])
            for key in ['dark','hue']:
                for col in ['growth','flip']:log(key+'/'+col,motion['steps'][key][name][col]['worse'])
            for mode in ('normal','isolated'):
                for ref in ('raw/hue','raw/empty','fp16_rgb8/hue','fp16_rgb8/empty'):
                    for key in ('step_worse','new_over1','peak_step_worse'):
                        log('transfer/'+mode+'/'+ref+'/'+key,transfer[mode][ref][key][t])
            for code in ['raw','fp16_rgb8']:
                for metric,a in blind['overall'][code].items():
                    log('blind/'+code+'/'+metric,a['worse'][j])
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run(['sha256sum','-c','arastirma/sade-v4/v3.sha256'],check=True,cwd=ROOT)
    motion=replay(phases)
    motion=json.loads(json.dumps(motion,allow_nan=False))
    assert motion==read('motion')
    blind=read('blind')
    assert len(blind['cases'])==48
    for path,digest in blind['candidates'].items():assert sha(D/path)==digest
    items=summarize(motion,blind)
    rejected=defects(motion,blind)
    assert len(rejected)==15
    write('summary',items)
    write('regressions',rejected)
    print('Observed regressions', sum(bool(v) for v in rejected.values()),'of',len(rejected))
    print('Hardware acceptance unavailable')
    if '--require-clean' in sys.argv:
        raise SystemExit('No hardware or game certificate. V3 retained.')
