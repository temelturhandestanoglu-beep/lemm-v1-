"""Evidence-bound decisions for this experiment. No aggregate pass on incomplete hardware."""
import gzip,json
from identity import candidate,EV,HERE,ROOT,read,sha,digest,encode,atomic
import gate32,package32 as pkg
PASS,FAIL,UNKNOWN,NA='GEÇTİ','KALDI','BELİRSİZ','ÖLÇÜLMEDİ'
def need(flag):
    if not flag:raise ValueError('incomplete or conflicting evidence')
def load(name):return json.loads(gzip.decompress((EV/name).read_bytes()))
def controls(r,model,package):
    need(r['model']==model and r['package']==package and r['independent_zero_identity'])
    need(set(r['cases'])=={'missing','zero','wrong-valid-spatial','wrong-valid-F','version','width','truncated','modified'})
    for v in r['cases'].values():
        need(v['frames']>=63 and v['reason'] and v['applied']==v['screen_max']==v['off_max']==0)
def play(r,model,package,level):
    pkg.check_presentation(r,model)
    a=r['identity']
    need(a['package']==package and all(a[k]==model for k in ('selected','loaded','installed','evaluated')))
    need(r['run']['model']==model and r['run']['level']=='map-easy/'+level and r['run']['key']=='F3')
    need(r['all_play']['seconds']>=8 and r['counts']['toggles']==3 and r['counts']['on']>0 and r['counts']['off']>0)
    need(len(r['samples'])==6 and len({s['frame'] for s in r['samples']})==6)
    for v in r['samples']:
        hashes=v['rgb_sha256']
        need(hashes['Z']==hashes['P'] and len(hashes['P'])==64)
        if v['active']:need(v['distinct_F_roi']>=64 and v['visible_roi']>=64)
        else:need(hashes['X']==hashes['Y'])
def install(r,spec):
    need(r['spec']==spec and r['files']['weights.g2']==spec['candidate']['sha256'])
    need(set(r['files'])==pkg.NAMES and r['package']==digest(encode([spec,r['files']])))
    return r['package']
def cycle(c,spec):
    model=spec['candidate']['sha256']
    need(c['offline_cache_only'] and c['stock']['stock'] and len(set(c['stock']['frames']))==2)
    first=install(c['before'],spec)
    after=install(c['after'],spec)
    need(first==after==c['rollback']['package'] and c['rollback']['removed']==c['before']['files'])
    for v in ('first','second'):
        play(c[v],model,first,'easy')
        need(c[v]['run']['binary']==c['before']['files']['neverball-s32'])
    need(c['first']['run']['utc']!=c['second']['run']['utc'])
    need(c['train']['final']==model and c['train']['config']['steps']==400)
def live(name,spec):
    model=spec['candidate']['sha256']
    receipt=read(EV/f'install-{name}.json')
    package=install(receipt,spec)
    controls(read(EV/f'controls-{name}.json'),model,package)
    starts=set()
    for level in ('easy','fence'):
        r=read(EV/f'play-{name}-{level}.json')
        play(r,model,package,level)
        need(r['run']['binary']==receipt['files']['neverball-s32'])
        starts.add(r['run']['utc'])
        t=read(EV/f'target-{name}-{level}.json')
        need(t['identity']['evaluated']==model and t['identity']['package']==package and t['complete'])
        need(len(t['frames'])==3 and len({v['tick'] for v in t['frames']})==3)
        for v in t['frames']:
            need(v['valid'] and v['expected_max']<=1 and v['visible']>=64 and v['signal'])
            need(set(v['rgb8_max'])=={'duplicate','unchanged','repeat','presented'} and not any(v['rgb8_max'].values()))
    need(len(starts)==2)
    life=read(EV/'lifecycle32.json')
    need(life['package_unchanged'] and life['sha256']==model and [v['level'] for v in life['sessions']]==['easy','fence'])
    for s in life['sessions']:
        need(s['clean_exit'] and not s['errors'] and s['identity']['package']==package and s['identity']['evaluated']==model
             and s['events']['exclusive_blocked'] and s['events']['default_off'] and s['movement']>.01 and s['inputs']>0)
    cycle(read(EV/'clean.json'),spec)
    return PASS
def learning(name,r,manifest):
    import score32,light32
    ident=candidate(name)[0]['sha256']
    recipe=light32.recipes('exam')
    need(manifest['split']==r['split']=='exam' and manifest['source']==light32.source() and len(manifest['scenes'])==8)
    need(sha(EV/'exam.json')==r['manifest'] and r['models'][name]==ident and r['repeat']<=1e-6 and r['script']==sha(score32.__file__))
    need(set(r['scores'])==set(score32.DOMAINS))
    for entry,expected in zip(manifest['scenes'],recipe,strict=True):
        need(all(entry[k]==v for k,v in expected.items()) and entry['repeat_max']<=1e-6)
    rows=load('opponent.json.gz')
    for seed in (391,947,2027):
        z=rows[f'{name}-{seed}']
        need(z['config']['steps']==z['curve'][-1]['i']==400 and z['config']['seed']==seed)
        need(min(z['max_grad'].values())>0 and max(z['changes'].values())>0)
        if seed==391:need(z['final']==ident)
    p=load('parity-g32.json.gz')
    need(p['candidate']==candidate(name)[0] and p['passed'] and p['vulkan'] and all(p['decisions'].values()))
    failed=False
    for domain,values in r['scores'].items():
        need(set(values)=={v['asset'] for v in recipe})
        for family,models in values.items():
            need(set(models)==set(read(gate32.LOCK)['controls']) and models['raw']==models['identity'])
            for m in models.values():need(m['frames']==24 and m['mae_n']>=64 and m['mae'] is not None)
        for other in score32.BASELINES:
            v=score32.compare(values,name,other,'mae',r['repeat'])
            if not v['gain'] or v['protection']!=PASS:failed=True
    return FAIL if failed else PASS

def image(name,obj):
    import score32
    sh=load(f'shape-{name}.json.gz')
    need(sh['model']==candidate(name)[0]['sha256'] and len(sh['families'])==8)
    total=sh['p1']['totals']
    need(total['rows']==10080)
    if total['transition_missing'] or any(total[k]>.1 for k in ('position','width','transition')):return FAIL
    if sh['gray']['pre_error']['peak']>.001 or any(v['lost'] or v['vanished'] or v['position']['peak']>.1 or
        v['width']['peak']>.1 for v in sh['families'].values()):return FAIL
    for domain in obj['scores'].values():
        for control in ('raw','s32','refit','pixel'):
            for k in score32.METRICS:
                if score32.compare(domain,name,control,k,obj['repeat'])['protection']==FAIL:return FAIL
    # No positive identity-quality decision from a stylised bust or a simulated HUD.
    return UNKNOWN

def hardware_status(rows,model):
    if not rows:return NA
    if len(rows)!=12:return UNKNOWN
    import hardware
    for i,order in enumerate(((1,2),(2,1),(1,2))):
        for j,(w,h) in enumerate(((1920,1080),(2560,1440))):
            for a,mode in enumerate(order):
                r=rows[i*4+j*2+a]
                if r['identity']['loaded']!=model or r['run']['route']!=mode or r['run']['capture']:return FAIL
                if mode==2 and r['identity']['evaluated']!=model:return FAIL
                hardware.validate(r,w,h,mode)
                if r['warmup']['frames']!=120 or r['steady']['seconds']<120:return UNKNOWN
                if mode==2 and (r['steady']['fps']<60 or r['steady']['frame_ms']['p99']>16.667):return FAIL
    return PASS
def appearance(r,model):
    need(r['model']==model)
    if not r['accepted']:return NA
    if r['split']!='exam' or len(r['accepted'])<8:return UNKNOWN
    import silver32
    return silver32.decide(r['rows'])
def verify(name,full=True):
    lock=gate32.check(name)
    n=gate32.verify_files() if full else None
    model=lock['candidate']['sha256']
    spec=lock['spec']
    a=read(EV/'start.json')
    need(a['verify']['a1']==189 and a['expected']==gate32.candidate('s32')[0]['sha256'])
    exam=load('blind.json.gz')
    result={'A':PASS,'B':learning(name,exam,read(EV/'exam.json')),'C':image(name,exam)}
    d=live(name,spec)
    result['D']=d
    need(install(read(EV/f'install-{name}.json'),spec)==read(EV/f'play-{name}-easy.json')['identity']['package'])
    result['E']=FAIL if FAIL in (result['B'],result['C'],d) else UNKNOWN
    result['F']=appearance(read(EV/f'silver-{name}.json'),model)
    result['G']=NA
    recovery=read(EV/'resume-check.json')[name]
    need(recovery['continuous']==recovery['final'] and recovery['paused']==3 and recovery['steps']==7)
    result['H']=UNKNOWN
    if (EV/'handover.json').is_file():
        rec=read(EV/'handover.json')
        need(rec['model']==model and rec['resume']['phase']=='recorded' and rec['resume']['model']==model and
             rec['resume']['lock']==sha(gate32.LOCK) and rec['resume']['step']==400 and rec['archive_verified'] and
             rec['tests']['count']>0 and rec['tests']['skipped']==0)
        result['H']=PASS
    if d!=PASS:result['B']=FAIL
    return dict(name=name,model=model,status=result,files=n,source=lock['source'],lock=sha(gate32.LOCK),
                accepted=all(result[k]==PASS for k in 'ABCDEH'))
