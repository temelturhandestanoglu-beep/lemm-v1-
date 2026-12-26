"""Parse recorded GPU marker lines, verify controls, compare like-for-like masks."""
import sys,json,math,statistics,tempfile
from pathlib import Path
from statistics import mean
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'bkontrol'))
import measure as old
from read_ci import K,D as extra
EV=D/'evidence'
variants={'early':['shade','join','ridge'],'late':['repair','chroma','lean'],'texture':['weave','agree','resolve']}
base=['V3','hybrid']
nets=['base','alt']
def read(phase,net):
    methods=base+variants[phase]
    lines=(EV/(phase+'-'+net+'.txt')).read_text().splitlines()
    ages={}
    for row in lines:
        if not row.startswith('AAGE '):continue
        _,surface,event,m,*vals=row.split()
        key=(net,surface,event,m)
        assert key not in ages and len(vals)==6
        ages[key]=list(map(float,vals))
        assert all(math.isfinite(x) and x>=0 for x in ages[key])
    assert len(ages)==(90 if phase=='texture' else 0)
    lines=[row for row in lines if not row.startswith('AAGE ')]
    assert len(lines)==350 and lines[255]=='ASTART '+net and lines[256].startswith('AFIELDS ')
    assert lines[-3:]==['ALOCK 1 colour walk30 4 0','ALOCK 2 dark flash6 4 0','ADONE 2400 frames 18 scenes 2 locked']
    prior=old.parse('mix',net)
    with tempfile.TemporaryDirectory() as tmp:
        p,q=old.ev,old.second
        try:
            old.ev,old.second=Path(tmp),methods
            (old.ev/('mix-'+net+'.txt')).write_text('\n'.join(lines[:255])+'\n')
            core=old.parse('mix',net)
        finally:old.ev,old.second=p,q
    for a,b in zip(prior,core):
        for k in base:assert a[k]==b[k],('control drift',phase,net,k)
    cols=lines[256].split()[4:]
    assert cols=='delta_scene delta_control pixels first first3 first6 last3 rms6 peak p99 area2 temporal wall_dt quiet quiet_n chroma scene_mae control_mae residual_mae worst_age'.split()
    match={v:{} for v in methods}
    for row in lines[257:-3]:
        tag,s,e,v,*data=row.split()
        assert tag=='AROW' and v in methods and s in ('dark','mid','colour')
        assert e in ('walk30','walk60','rise','fall','flash5','flash6')
        vals=dict(zip(cols,map(float,data),strict=True))
        assert all(math.isfinite(x) and x>=0 for x in vals.values())
        assert vals['pixels']=={'walk30':11172,'walk60':4746}.get(e,77044)
        assert bool(vals['quiet_n'])==e.startswith('walk')
        assert abs(.5*(vals['first3']+vals['last3'])-vals['first6'])<1e-10
        assert vals['area2']<=1 and vals['p99']<=vals['peak']<=255
        assert vals['worst_age']>=vals['first']
        if v=='V3':assert vals['delta_scene']==vals['delta_control']==vals['residual_mae']==0
        key=(net,s,e)
        assert key not in match[v]
        if ages:
            row=ages[(*key,v)]
            for k,num in [('first',row[0]),('first3',mean(row[:3])),('last3',mean(row[3:])),('first6',mean(row)),('worst_age',max(row))]:
                assert abs(vals[k]-num)<1e-10
        match[v][key]=vals
    for r in match.values():assert len(r)==18 and r.keys()==match['V3'].keys()
    return ({v:{(net,g):val for g,val in rows.items()} for v,rows in core[0].items()},core[1],core[2],match)
def merged(phases):
    groups=({}, {}, {}, {})
    replicated=0
    for phase in phases:
        for net in nets:
            for out,allrows in zip(groups,read(phase,net)):
                for m,rows in allrows.items():
                    target=out.setdefault(m,{})
                    for k,r in rows.items():
                        if k in target:
                            assert target[k]==r and m in base
                            replicated+=1
                        target[k]=r
    assert replicated==(len(phases)-1)*236
    print('prior matches',164*len(phases),'between runs',replicated)
    return groups
def summaries(data,keys,cols):
    out={}
    for name,rows in data.items():
        terms=out[name]={}
        for col in cols:
            valid=[k for k in keys if rows[k][col]!=None]
            if not valid: continue
            xs=[rows[k][col] for k in valid]
            t=terms[col]=dict(mean=mean(xs),count=len(xs),worst=max(xs))
            for ref in base:
                d=[rows[k][col]-data[ref][k][col] for k in valid]
                t['above_'+ref]=sum(x>1e-12 for x in d)
                t['below_'+ref]=sum(x< -1e-12 for x in d)
                t['maxdiff_'+ref]=max(d)
    return out
def score(phases):
    inj,pan,wall,after=merged(phases)
    s={}
    for tag in ('dark','effects','intact','moving','same_stress'):
        s[tag]=summaries(wall,old.read_ci.subset(wall['V3'],tag),K[3:16]+['staticDrift']+extra[:5])
    for tag in ('inside','spill','outside','edge','strip'):
        s[tag]=summaries(inj,[k for k in inj['V3'] if k[1]==tag],['rmse','area','chroma','peak'])
    for name,frac in [('pan',True),('integer',False)]:
        s[name]=summaries(pan,[k for k in pan['V3'] if (k[1]<1)==frac],old.read_pan.cols[2:-2]+['area'])
    for name in ['walk','dark_walk','mid_walk','colour_walk','light','dark_light','mid_light','colour_light','rise','fall','flash']:
        def include(key):
            _,s,e=key
            if '_' in name and s!=name.split('_')[0]:return False
            token=name.split('_')[-1]
            return not e.startswith('walk') if token=='light' else e.startswith(token)
        cols=['first','first3','first6','last3','rms6','peak','p99','area2','temporal','wall_dt','chroma','residual_mae','worst_age']
        if name.endswith('walk'):cols+=['quiet']
        s[name]=summaries(after,[k for k in after['V3'] if include(k)],cols)
    print('each entry: mean / cases above V3')
    print(' '.join(pan))
    for g,c in [('dark','trail'),('dark','fluct'),('effects','trail'),('effects','near1'),('effects','near2'),('intact','trail'),('intact','fluct'),('intact','control'),('walk','first3'),('dark_walk','first3'),('dark_walk','first6'),('dark_walk','temporal'),('walk','temporal'),('light','first6'),('light','first'),('light','temporal'),('rise','first6'),('fall','first6'),('flash','first6'),('dark_light','first6'),('mid_light','first6'),('colour_light','first6'),('pan','temporal'),('pan','stop'),('inside','rmse'),('spill','rmse')]:
        print(g,c,*(f"{v[c]['mean']:.5f}/{v[c]['above_V3']}" for v in s[g].values()))
    return s
def temporal():
    curves={}
    for net in nets:
        for row in (EV/('texture-'+net+'.txt')).read_text().splitlines():
            if not row.startswith('AAGE '):continue
            _,surface,event,m,*vals=row.split()
            groups=['walk' if event.startswith('walk') else 'light',event]
            groups+=[surface+'_'+groups[0]]
            for g in groups:
                curves.setdefault(g,{}).setdefault(m,[]).append(list(map(float,vals)))
    out={}
    for g,values in curves.items():
        out[g]={m:[mean(vals) for vals in zip(*records)] for m,records in values.items()}
    (EV/'ages.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    result=score(sys.argv[1:] or list(variants))
    if not sys.argv[1:]:temporal()
    if not sys.argv[1:]:(EV/'scores.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
