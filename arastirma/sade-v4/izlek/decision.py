"""A red screen is decisive. A green screen can never certify FPS or visible quality."""
import json,sys
from functools import lru_cache
from statistics import mean
from math import sqrt
from verify import E,names,load
get=lru_cache(None)(load)
suites=('filament','transverse','oblique')
regions=('inside','edge')
def tiles(mode='test'):
    return [v for by in get('tiles').values() for k,v in by.items()
            if mode=='all' or (k=='0')==(mode=='fit')]
def scalar(a,m,k):
    return sqrt(mean(r[m][k]**2 for r in a))
def higher(a,m,k):
    return sum(r[m][k]>r['V3'][k]+1.e-10 for r in a)
def fields(suite,region,mode='normal',stim='hue'):
    return get(suite)['groups'][mode+'/'+region]['fp16_rgb8'][stim]
def wire(i,mode='normal',stim='hue'):
    items=[fields(t,g,mode,stim)for t in suites for g in regions]
    return dict(step=[n['step'][i]for n in items],new=sum(n['new_over1'][i]for n in items),bad=sum(n['step_worse'][i]for n in items))
def screen():
    data=get('scores')
    out={}
    for i,m in enumerate(names[1:],1):
        r=out[m]={}
        def log(label,n,total):
            if n:r[label]=[n,total]
        for mode in ('normal','isolated'):
            for stim in ('hue','empty'):
                q=wire(i,mode,stim)
                log(mode+'/'+stim+'/rms',q['bad'],192)
                log(mode+'/'+stim+'/new_gt1',q['new'],18432 if stim=='hue'else 36864)
        hold=get('unseen')
        for mode in ('normal','isolated'):
            for pair in ('hue','empty'):
                q=hold[mode]['fp16_rgb8/'+pair]
                log('fresh/'+mode+'/'+pair+'/new_gt1',q['new_over1'][i],hold['transitions_per_mode'][pair])
                log('fresh/'+mode+'/'+pair+'/rms',q['step_worse'][i],2304)
                log('fresh/'+mode+'/'+pair+'/peak',q['peak_step_worse'][i],2304)
        for side in ('before','after'):
            ret=get('return_'+side)
            for col in ('rgb','color','gradient','rgb8','peak8','new2'):
                log('return_'+side+'/'+col,ret['worse'][col][i],ret['counts']['streams'])
        for label,v in get('terrain')['groups'].items():
            for stim,k in v['fp16_rgb8'].items():
                log('tone/'+label+'/'+stim,k['new_over1'][i],k['stable'])
        for u in ('test','fit'):
            t=tiles(u)
            for metric in ('N3','dark','color','horizontal','edge'):
                log(u+'/'+metric,higher(t,m,metric),len(t))
            log(u+'/worse_N3',sum(z[m]['worse'] for z in t),len(t)*32)
            log(u+'/clip8',sum(z[m]['clip8']>0 for z in t),len(t))
        log('test/N3mean',int(scalar(tiles(),m,'N3')>=scalar(tiles(),'V3','N3')),1)
        for key,metrics in [('dark','trail fluct control chroma'),('hue','trail fluct control chroma'),
            ('dark_walk','first6 temporal away'),('tint_walk','first6 temporal'),
            ('light18','first6 age2'),('flash5','age3'),('effects','near2'),('pan','temporal stop'),
            ('intact','control'),('spill','rmse')]:
            for col in metrics.split():
                row=data[key][m][col]
                log(key+'/'+col,row['V3']['worse'],row['n'])
        for surface in ('dark','hue'):
            for axis in ('growth','flip'):
                log(surface+'/'+axis,get('moves')[surface][m][axis]['worse'],8)
        for key in ['exposure','spectrum']:
            b=get(key)
            for col in ('rms','color','old','overshoot','away'):
                log(key+'/'+col,b['worse']['raw'][col][i],b['n'])
        for col in ('rms','step','away'):
            v=[e['raw']['pair'][col] for g in get('transitions')['cases'].values()for e in g.values()]
            log('pair/'+col,sum(a[i]>a[0]+1.e-10 for a in v),len(v))
        for key,probe in get('boundary').items():
            log('grey/'+key,probe[m]['tint'],probe[m]['n'])
        for key,row in get('rails')['summary'].items():
            for metric in ('new_both','backsteps'):
                log('rails/'+key+'/'+metric,row[m].get(metric,0),row[m]['sweeps']*255)
        for key,group in get('flicker')['mean'].items():
            row=group['paired' if 'paired' in group else 'three']
            for col in ('step','away','rounded_step'):
                log('flicker/'+key+'/'+col,int(row[col][i]>row[col][0]+1.e-10),1)
        for key,values in get('continuous')['mean'].items():
            log('continuous/'+key,int(values[i]>values[0]+1.e-10),1)
    return out
if __name__=='__main__':
    bad=screen()
    print('Regression in',sum(bool(v)for v in bad.values()),'of',len(bad))
    (E/'regressions.json').write_text(json.dumps(bad,allow_nan=False,indent=1)+'\n')
    if '--require-clean' in sys.argv and all(bad.values()):sys.exit(1)
