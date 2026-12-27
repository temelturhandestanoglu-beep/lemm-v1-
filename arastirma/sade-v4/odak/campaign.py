"""Check one predeclared collection of game traces without accepting a release."""
import csv,io,json,math,runpy,sys
from copy import deepcopy
from pathlib import Path

BASE=Path(__file__).resolve().parent.parent/'izlek/donanim'
def load(name):
    # Keep crosscheck and its paired import isolated from unrelated test modules.
    prev_path=sys.path[:]
    modules=('paired','crosscheck')
    old={k:sys.modules.pop(k) for k in modules if k in sys.modules}
    try:
        sys.path.insert(0,str(BASE))
        return runpy.run_path(str(BASE/name))
    finally:
        sys.path[:]=prev_path
        for k in modules:sys.modules.pop(k,None)
        sys.modules.update(old)

cross=load('crosscheck.py')
need=cross['need']
fixed=('kind','adapter','machine','candidate','v3_sha256','v4_sha256','queue','vsync','latency_mode','input_method','meter')
settings=('gpu','driver','build','power','fg','cap','controls')

def design(record):
    return deepcopy({k:v for k,v in record.items() if k!='trace_sha256'})

def identity(m):
    return tuple(m[k]for k in fixed)+tuple(m['settings'][k]for k in settings)

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'duplicate key')
        out[k]=v
    return out

def check(plan,observations):
    need(isinstance(plan,list)and len(plan)>0,'empty design')
    need(len(observations)==len(plan),'missing or extra experiment')
    need(all(identity(x)==identity(plan[0])for x in plan),'mixed study conditions')
    need(len({(p['game'],p['game_build'],*(p['settings'][k]for k in ('scene','resolution','model')))
              for p in plan})==len(plan),'duplicate experiment')
    seen=set()
    reports=[]
    for spec,(manifest,raw)in zip(plan,observations,strict=True):
        need(spec==design(manifest),'unexpected measurement')
        report=cross['screen'](manifest,raw)
        data=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        need(next(data)==cross['HEADER'],'trace schema')
        captures={row[-3]for row in data}
        need(not seen.intersection(captures),'shared capture across settings')
        need(len(captures)==6*len(report['blocks']),'capture count')
        seen.update(captures)
        reports.append(report)
    size=sum(len(report['metrics'])for report in reports)
    status='no_loss_observed_in_sample'
    worst={}
    for j,report in enumerate(reports,1):
        blocks=report['blocks']
        k=cross['rank'](len(blocks),size)
        for metric,s in report['metrics'].items():
            deltas=[max(block['differences_ms'][metric])for block in blocks]
            peak=max(deltas)
            need(peak==s['max_ms']and math.isfinite(peak),'bad contrast')
            upper=sorted(deltas)[k-1]+s['error_ms'] if k else None
            if upper is not None:
                need(math.isfinite(upper) and upper>=s['median_upper_ms'],'bad family bound')
            s.update(family_rank=k,family_upper_ms=upper)
            if metric not in worst or worst[metric]['delta_ms']<peak:
                r=deltas.index(peak)
                worst[metric]=dict(experiment=j,round=blocks[r]['round'],delta_ms=peak,
                    pair=['v4-v3a','v4-v3b','v4a-v3','v4b-v3'][blocks[r]['differences_ms'][metric].index(peak)])
            if peak>0:status='adverse_sample'
            elif status!='adverse_sample' and (upper is None or upper>0):status='inconclusive'
    return dict(kind=plan[0]['kind'],candidate=plan[0]['candidate'],captures=len(seen),
                contrasts=size,worst=worst,signal=status,verified=False,reports=reports)

def run(folder):
    def read(p):return json.loads(p.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
    plan=read(folder/'plan.json')
    labels=[f'{j:03}' for j in range(1,len(plan)+1)]
    files={'plan.json'}|{k+ext for k in labels for ext in ('.json','.csv')}
    need(files=={p.name for p in folder.iterdir() if p.suffix.lower() in ('.csv','.json')},'file set')
    return check(plan,[(read(folder/(k+'.json')),(folder/(k+'.csv')).read_bytes())for k in labels])

if __name__=='__main__':
    try:
        print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False,ensure_ascii=False))
    except (ValueError,OSError,KeyError,ArithmeticError,TypeError,IndexError,csv.Error) as exc:
        sys.exit(f'Kayıt reddedildi. {exc}')
