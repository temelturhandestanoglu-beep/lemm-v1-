"""Recheck clip coverage, protections and per-case regressions. No aggregate rescue."""
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

DIR=Path(__file__).resolve().parent/'evidence'
NETS=('base','alt')
FIELDS='mae area control step temporal chroma raw_gradient first second age1 age2 age3 peak samples controls'.split()
def check(valid, why):
    if not valid: raise ValueError(str(why))
def metrics(values):
    check(len(values)==15, values)
    z=dict(zip(FIELDS,map(float, values)))
    check(all(isfinite(x) and x>=0 for x in z.values()),z)
    check(0<=z['area']<=1 and z['samples']>0 and z['samples']%3==0 and z['controls']%3==0,z)
    check(z['mae']<=z['peak']<=255 and z['chroma']<=510,z)
    return z

def load(name,net,source=None):
    rows,ones,extra={},{},{}
    variants={'ab':'AB','cd':'CD','fg':'FG'}[name]
    count={'ab':8,'cd':16,'fg':32}[name]
    cases={(i,h) for i in range(4 if name=="fg" else 0,count) for h in (30,45,60,90) if i<4 or h==30}
    wanted={(i,h,p,m) for i,h in cases for p in (1,2,3) for m in ('V3',*variants)}
    more={(i,p,m) for i,h in cases if i>=4 and name!='ab' for p in (1,2,3) for m in variants}
    lines=(source if source is not None else (DIR/f'{name}-{net}.txt').read_text()).splitlines()
    if name=='fg':
        static=[l.split() for l in lines if l.startswith('STATIC ')]
        check(len(static)==3 and [k[1] for k in static]==['v3','F','G'],'missing static counts')
        check(all(x[2:5]==static[0][2:5] for x in static) and all(int(a)>0 for a in static[0][2:5]),'read/write/barrier count')
        lines=[l for l in lines if not l.startswith('STATIC ')]
    for l in lines[:-1]:
        a=l.split()
        if a[0]=='ONE':
            k=tuple(map(int,a[1:3]))
            check(len(a)==6 and k not in ones,l)
            ones[k]=tuple(map(float,a[3:]))
            check(all(isfinite(x) and x>=0 for x in ones[k]),l)
        elif a[0]=='ROW':
            i,h,p=map(int,a[1:4]); m=a[4];k=i,h,p,m
            z=metrics(a[6:])
            check(k not in rows and int(a[5])>=0 and ((4<=i<12 or 16<=i<30) or z['controls']>0),l)
            rows[k]=dict(changed=int(a[5]),**z)
            if m=='V3':check(rows[k]['changed']==0,l)
        elif a[0]=='EXTRA':
            k=int(a[1]),int(a[2]),a[3]
            check(len(a)==8 and k not in extra,l)
            extra[k]=dict(zip(('during','later','outside','bare'),map(int,a[4:])))
            check(min(extra[k].values())>=0,l)
        else:raise ValueError(l)
    check(rows.keys()==wanted and ones.keys()==cases and extra.keys()==more, 'incomplete grid')
    clips=len(cases)*19
    totals=[sum(v['changed'] for k,v in rows.items() if k[-1]==m) for m in variants]
    check(lines[-1]==f'DONE clips {clips} frames {12*clips} changed {totals[0]} {totals[1]}','invalid totals')
    for (i,h,p,m),z in rows.items():
        ref=rows[i,h,p,'V3']
        check((z['samples'],z['controls'])==(ref['samples'],ref['controls']), 'mask changed')
        locked=(m in 'AB' and p==1) or (m=='A' and p==2) or (m=='C' and p!=1) or (m in ('D','F','G') and p==1)
        if not z['changed'] or locked:check(z==ref,'protected output differs')
    return rows,ones,extra

def summary(data,method,power,scenes):
    pairs=[]; extras=[]
    for net,(rows,_,ex) in data.items():
        for (i,h,p,m),z in rows.items():
            if i not in scenes or power!=p or method!=m:continue
            pairs.append((f'{net}/{i}/{h}',rows[i,h,p,'V3'],z))
            if (i,p,m) in ex:extras.append(ex[i,p,m])
    result={'cases':len(pairs),'channels':sum(y['changed'] for _,x,y in pairs)}
    for field in FIELDS[:-2]:
        a=[x[field] for _,x,y in pairs];b=[y[field] for _,x,y in pairs]
        worse=[k for k,x,y in pairs if y[field]>x[field]]
        j=max(range(len(a)),key=lambda j:b[j]-a[j])
        result[field]=dict(before=fmean(a),after=fmean(b),worse=len(worse),
                           better=sum(x>y for x,y in zip(a,b)),
                           worst=[pairs[j][0],a[j],b[j]] if worse else None)
    if extras:
        for key in extras[0]:result[key]=sum(e[key] for e in extras)
    return result

def verdict(rows):
    reasons=[]
    for group,s in rows.items():
        for f in ('mae','area','control','step','temporal','chroma','peak','first','second','age1','age2','age3'):
            if s[f]['worse']:reasons.append(f'{group}/{f}')
        for f in ('outside','later','bare','during'):
            if s.get(f):reasons.append(f'{group}/{f}')
        if group in ('movement','check') and s['channels']:reasons.append(group+'/changed')
        if group in ('design','decision') and any(s[f]['before']<=s[f]['after'] for f in ('mae','area')):
            reasons.append(group+'/no_trail_gain')
        if group in ('effects','extra') and 'during' in s and s['first']['before']<=s['first']['after']:
            reasons.append(group+'/no_recovery_gain')
    return dict(result='hold' if reasons else 'requires further checks',reasons=reasons,groups=rows)

def report(cd=True):
    d={n:load('ab',n) for n in NETS}
    output={'ab':{}}
    for method,p in [('A',3),('B',2),('B',3)]:
        groups=dict(design=range(2),decision=range(2,4),all_motion=range(4),effects=range(4,8))
        output['ab'][method+str(p)]=verdict({g:summary(d,method,p,S) for g,S in groups.items()})
    if cd:
        e={n:load('cd',n) for n in NETS}
        for n in NETS:
            for k,v in d[n][0].items():
                if k[-1]=='V3': check(v==e[n][0][k],('baseline changed',n,k))
            for k,v in d[n][1].items():check(v==e[n][1][k], ('direct changed',n,k))
        output['cd']={}
        for method,p in [('C',1),('D',2),('D',3)]:
            groups=dict(movement=range(4),effects=range(4,8),extra=range(8,16))
            output['cd'][method+str(p)]=verdict({g:summary(e,method,p,S) for g,S in groups.items()})
    return output

def tones():
    data={n:load('fg',n) for n in NETS}
    for n in NETS:
        r=load('cd',n)[0]
        for k,v in data[n][0].items():
            if k[-1]=='V3' and k in r:check(v==r[k],('baseline changed',n,k))
    groups=dict(effects=range(4,16),extra=range(16,22),check=range(22,24),new=range(24,32))
    results={}
    for m in 'FG':
        for p in (2,3):
            table={key:summary(data,m,p,g) for key,g in groups.items()}
            out=verdict(table)
            z=table['new']
            if z['first']['before']<=z['first']['after']:
                out['reasons'].append('new/no_recovery_gain');out['result']='hold'
            results[m+str(p)]=out
    return results

def phase(name='ce'):
    letters,width,height,stop={'ce':('CE',384,216,24),'hi':('HI',512,288,32),'jk':('JK',512,288,40)}[name]
    names='samples affected closer worse v3_l1 candidate_l1 exact peak_increase colour_worse'.split()
    time=['before','active','return','rest']
    measured={}
    for n in NETS:
        lines=(DIR/f'{name}-{n}.txt').read_text().splitlines()
        if name!='ce':
            fixed=[z.split() for z in lines if z.startswith('STATIC ')]
            check(len(fixed)==3 and [v[1] for v in fixed]==['v3',*letters],'static grid')
            check(all(x[2:5]==fixed[0][2:5] for x in fixed),'static image accesses or barriers changed')
            lines=[l for l in lines if not l.startswith('STATIC ')]
        check(lines[-1]==f'CHECKED {(stop-4)*96} frames {(stop-4)*4} records',lines[-1])
        for line in lines[:-1]:
            a=line.split()
            check(len(a)==40 and a[0]=='PROBE',line)
            i,s,m=int(a[1]),int(a[2]),a[3]
            key=n,i,s,m
            check(key not in measured,line)
            stats=list(map(int,a[4:]))
            check(min(stats)>=0,line)
            cells=[dict(zip(names,stats[x:x+9])) for x in range(0,36,9)]
            check(sum(x['samples'] for x in cells)==width*height*3*12,line)
            for x in cells:
                check(x['closer']+x['worse']<=x['affected']<=x['samples'] and x['exact']<=x['closer'],line)
            measured[key]=dict(zip(time,cells))
    check(measured.keys()=={(n,i,s,m) for n in NETS for i in range(4,stop) for s in (0,1) for m in letters},'grid')
    totals={}
    for m in letters:
        # The deterministic substitute has no style input on Real. Only compare
        # grade-enabled candidates to V3 for interventions, never to Real for quality.
        guarded=[a for (n,i,s,code),a in measured.items() if code==m and s==1]
        totals[m+'_style1']={t:sum(a[t]['affected'] for a in guarded) for t in time}
        if name!='ce':check(not any(totals[m+'_style1'].values()),'style lock')
        for tag,ids in [('repeat',range(4,16)),('independent',range(16,24)),('motion',range(22,24)),('new',range(24,min(32,stop))),('final',range(32,stop))]:
            rows=[a for (n,i,s,code),a in measured.items() if code==m and i in ids and s==0]
            if not rows:continue
            totals[m+'_'+tag]={}
            for t in time:
                group={k:(max if k=='peak_increase' else sum)(r[t][k] for r in rows) for k in names}
                group['worse_cases']=sum(r[t]['candidate_l1']>r[t]['v3_l1'] for r in rows)
                group['changed_cases']=sum(r[t]['affected']>0 for r in rows)
                totals[m+'_'+tag][t]=group
    return totals


def pulse():
    columns='old now worse better changed chroma_old chroma_new area_old area_new peak_old peak_new stable'.split()
    out={}
    for net in NETS:
        seen=set()
        lines=(DIR/f'pulse-{net}.txt').read_text().splitlines()
        check(lines[-1]=='PULSED 4320 frames 144 records','partial pulse log')
        for line in lines[:-1]:
            if line.startswith('STATIC '):continue
            f=line.split();check(len(f)==40 and f[0]=='PULSE',line)
            i,p,m=int(f[1]),int(f[2]),f[3]
            key=i,p,m
            check(key not in seen,line)
            seen.add(key)
            for j,when in enumerate(('on1','on2','off1')):
                d=dict(zip(columns,map(int,f[4+j*12:16+j*12])))
                check(min(d.values())>=0 and d['worse']+d['better']<=d['changed']<=384*216*3,line)
                check(d['stable']<=d['changed'] and max(d['area_old'],d['area_new'])<=384*216,line)
                group='repeat' if i<32 else 'new'
                a=out.setdefault(m+str(p),{}).setdefault(group+'_'+when,dict(cases=0))
                a['cases']+=1
                for k in ('worse','changed','better','stable','old','now'):
                    a[k]=a.get(k,0)+d[k]
                for k in ('','chroma_','area_','peak_'):
                    key2=k+'regressions'
                    a[key2]=a.get(key2,0)+(d[k+'now' if not k else k+'new']>d[k+'old'])
        check(seen=={(i,p,m) for i in range(4,40) for p in (2,3) for m in 'FG'},'incomplete pulse grid')
    return out

def confirm():
    columns='changed bad not_exact protected boundaries worse_gradients worse_group_gradients max_increase old_l1 after_l1'.split()
    stats={}
    for n in NETS:
        rows=(DIR/f'confirm-{n}.txt').read_text().splitlines()
        check(rows[-1]=='GUARDED 1536 frames 56 records 456 protected','incomplete confirmation')
        code=[r.split() for r in rows if r.startswith('STATIC ')]
        check(len(code)==2 and [z[1] for z in code]==['v3','J'] and code[0][2:5]==code[1][2:5],'static mismatch')
        for line in rows[:-1]:
            if line.startswith('STATIC '): continue
            z=line.split()
            check(z[0]=='GUARD',line)
            i,mode,change=map(int,z[1:4])
            check((n,i,mode) not in stats and change>=0,line)
            if i>=46 or mode in (2,3,4,5):check(change==0,'protected mode')
            if mode in (0,1):
                vals=list(map(int,z[4:]))
                check(len(vals)==len(columns) and min(vals)>=0 and vals[0]==change,line)
                stats[n,i,mode]=dict(zip(columns,vals))
            else:
                check(len(z)==4,line)
                stats[n,i,mode]=dict(changed=change)
    check(stats.keys()=={(n,i,m) for n in NETS for i in range(40,48) for m in range(7)},'incomplete confirmation coverage')
    out={}
    for m in range(7):
        rows=[s for (n,i,mode),s in stats.items() if mode==m]
        out[m]={k:(max if k=='max_increase' else sum)(s[k] for s in rows) for k in rows[0]}
        out[m]['active_cases']=sum(s['changed']>0 for s in rows)
    check(out[0]['changed']>0,'inactive J')
    return out
if __name__=='__main__':
    print(json.dumps(dict(**report(),fg=tones(),ce=phase(),hi=phase('hi'),jk=phase('jk'),pulse=pulse(),confirm=confirm()),indent=1,allow_nan=False))
