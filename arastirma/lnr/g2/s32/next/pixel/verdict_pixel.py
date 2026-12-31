"""Recompute vetoes from the anonymous family rows. No open result grants acceptance."""
import json,hashlib,gzip,zipfile
from pathlib import Path
from integrity import HERE,ROOT,BASE,sha,must,read
from sealed import GOOD,BAD,UNK,NONE,combine,digest
from assess import quick
from screen import analyse
from pnet import load
from ptrain import key

def gz(rel):
    return json.loads(gzip.decompress((HERE/rel).read_bytes()))

def validate_models():
    found={}
    for path in sorted((HERE/'models').glob('*.lnr')):
        k=path.stem
        t=read('evidence/'+k+'.json')
        m=load(path)
        must(t['sha256']==sha(path) and t['task']==key(t['recipe']) and t['steps']==t['log'][-1]['step']
             and t['recipe']['args']['version']==m.version and t['recipe']['args']['width']==m.w,'training '+k)
        for p,expected in t['recipe']['source'].items():must(sha(HERE/p)==expected,'recipe '+p)
        must(t['task'] not in found,'duplicate')
        found[t['task']]=k
    return len(found)

def regression(name):
    refs=quick.archive()
    z=gz('assess/results/'+name+'.json.gz')
    must(z['model']==sha(HERE/'models'/(name+'.lnr')) and z['regression_only'],'wrong regression')
    rejected={}
    for domain in ('ray2','light32'):
        for mode in ('fp32','srgb8'):
            k=domain+'_'+mode
            panel=z['sets'][k]
            must(set(panel['rows'])==set(refs['R42'][k]['rows']),'family list')
            rows={f:dict(quick.controls(refs,k,f),Y=v['Y']) for f,v in panel['rows'].items()}
            result=quick.summarize(rows,domain,panel['repeat'])
            for metric,v in result.items():must(digest(v)==digest(panel[metric]),'mismatch '+k+' '+metric)
            flags=result['flags']
            rejected[k]={g:len(v) for g,v in flags.items()}
    return rejected

def game(name):
    path=HERE/'models'/(name+'.lnr')
    p=sha(path)
    d=gz('screen/'+name+'.json.gz')
    analyse.validate(d,path)
    v=read('engine/'+name+'-live.json')
    a=read('engine/'+name+'-parity.json')
    w=read('engine/'+name+'-windows.json')
    must(p==d['meta']['models']['Y']==v['run']['model']==a['spec']['sha256']==v['spec']['sha256']==w['model'],'mixed game weights')
    must(v['spec']['settings']==a['spec']['settings'] and v['spec']['source']==a['spec']['source'],'mixed program')
    archive=HERE/'engine'/(name+'-win.zip')
    must(sha(archive)==w['archive'],'source zip')
    if w['cross'] is not None:must(w['cross']['archive']==w['archive'],'cross zip')
    from engine.test_evidence import check_game
    check_game(v)
    with zipfile.ZipFile(archive) as z:
        must(z.read('selected.lnr')==path.read_bytes() and z.testzip() is None,'zip model')
    counts=v['summary']['counts']
    on=[s for s in v['samples'] if s['active']]
    must(on and all(s['passed'] for s in on) and all(s['visible_center']>=64 for s in on),'invisible')
    must(v['passed'] and v['functional_only'] and a['passed'] and a['rgb8_peak']<=1
         and counts['toggles']>=3 and counts['missed']==0 and counts['on']>=1,'live')
    return dict(model=p,archive=sha(archive),live=max(s['credited_s'] for s in v['active']),
                active=counts['on'],minimum=min(t['visible_center'] for t in d['rows']),
                game_pairs=len(d['rows']),limits=d['limits'],visible=d['visible'])

def compute(name='p07m'):
    n=validate_models()
    flags=regression(name)
    live=game(name)
    barriers={}
    for kind in ('geometry','temporal'):
        data=gz('assess/results/'+name+'-'+kind+'.json.gz')
        must(data['model']==live['model'] and data['regression_only'],'invalid '+kind)
        barriers[kind]=data['pass']
    rec=read('evidence/recovery.json')
    must(rec['uninterrupted']==rec['result']['model']==sha(HERE/'models/p07.lnr') and
            rec['result']['start']==400 and rec['match'],'resume')
    # No independent positives were opened. All four independent locks stay unspent.
    b=BAD if any(f['preservation'] or f['joint'] or f['screen'] for f in flags.values()) else UNK
    c=BAD if not all(barriers.values()) or any(f['trails'] for f in flags.values()) else UNK
    d=combine([live['limits']['status'],UNK if live['visible'] else BAD])
    h=UNK
    g=NONE
    e=combine([b,c,d,g,h])
    gates=dict(A=GOOD,B=b,C=c,D=d,E=e,F=dict(closer=NONE,appearance=NONE),G=g,H=h)
    passed=all(gates[k]==GOOD for k in 'ABCDEGH') and gates['F']['closer']==GOOD
    return dict(candidate=name,models=n,baseline=BASE,flags=flags,barriers=barriers,game=live,gates=gates,
                last_preserved='r42',latest_live_package='p17',best_verified=None,
                last_trained='p19-11',last_trained_sha=sha(HERE/'models/p19-11.lnr'),
                playable_closer=passed,accepted=passed and gates['F']['appearance']==GOOD,accepted_candidate=None)

def all_results():
    from ledger import report as render
    must((HERE/'OLCUMLER.md').read_text()==render(),'stale display table')
    state=compute()
    other=compute('p17')
    state['alternate']=other
    d=read('stride/p17d3-live.json')
    from engine.test_evidence import check_game
    check_game(d)
    must(d['spec']['sha256']==other['game']['model'] and d['spec']['name']=='p17d3','stride')
    state['latest_live']=dict(label='p17d3',package=d['package'],weights=d['spec']['sha256'],
         seconds=max(u['credited_s'] for u in d['active']),sampling_step=3,paired_game=False)
    state['trial_count']=len(list((HERE/'engine').glob('p*-live.json')))+1
    state['first_failure']='R42 ray2 global and moving MAE'
    state['last_verified_delivery']=dict(name='r42',weights=sha(HERE.parent/'models/r42.lnr'),
        zip=sha(HERE.parent/'delivery/r42-win-source.zip'))
    state['diagnostic_preference']=dict(model='p07m',basis='paired light, material, motion and delivery coverage',
                                        qualified=False)
    from wide import review
    wide=review.verify()
    state['p20']=wide
    state['last_direct_lng3']=state['last_trained']
    state['last_trained']=state['latest_research_model']='p20'
    state['last_trained_sha']=wide['model']
    state['stride_test']=state['latest_live']
    state['latest_live']=dict(label='p20',package=wide['package'],weights=wide['model'],
                              seconds=wide['seconds'],paired_game=False)
    state['trial_count']+=1
    state['lng3_models']=state['models']
    state['models']+=1
    state['gates']=dict(state['gates'])
    return state

def report():
    state=all_results()
    manifest=read('candidate.json')
    lock=read('lock.json')
    must(manifest['weights']==state['game']['model'] and manifest['archive']==state['game']['archive'],'manifest')
    must(lock['pins']==manifest and set(lock['independent'])=={'physical','geometry','game','silver'}
         and all(x=='unopened' for x in lock['independent'].values()),'exam lock')
    for k,h in manifest['files'].items():must(sha(HERE/k)==h,'manifest '+k)
    must(read('state.json')==state,'state drift')
    return state
