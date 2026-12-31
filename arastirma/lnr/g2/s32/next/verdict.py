"""Separate quality, observed presentation, platform, reference and delivery decisions."""
from vault import read,require,sha,HERE
PASS,FAIL,UNKNOWN,NONE='GEÇTİ','KALDI','BELİRSİZ','ÖLÇÜLMEDİ'
GROUPS=('all','static','moving',*(f'mat{k}' for k in range(1,7)))
MODES=('fp32','srgb8')

def combine(*votes):
    if not votes or all(k==NONE for k in votes):return NONE
    if FAIL in votes:return FAIL
    if all(k==PASS for k in votes):return PASS
    return UNKNOWN

def preservation(data,controls):
    failures=[]
    for signal in MODES:
        for domain in ('ray2','light32'):
            name=domain+'_'+signal
            item=data['sets'][name]
            for k in GROUPS:
                p=item['paired']['Y'][k]
                if p['reliable']:
                    if p['K']<1 or p['loss']['maximum']>.001:failures.append(name+' '+k)
                elif p['A']['mean']<-.001:failures.append(name+' '+k+' vs X')
        for name in ('X','color','refit-391','pixel-391'):
            p=controls[signal][name]['mae']
            if p['n']==8 and (p['minimum']<-.001 or p['ci'][0]<=.0001):
                failures.append(signal+' field vs '+name)
    return failures

def transport(cycle,negative,parity,high,paired,tag):
    if not (cycle['model']==negative['model']==parity['model']==high['build']['spec']['sha256']
            ==paired['model']==tag and cycle['package']==negative['package'] and
            cycle['binary']==negative['binary']==high['build']['installed_binary']):return FAIL
    if any(not parity[k]['passed'] or parity[k]['screen']>1 for k in ('cpu','vk')):return FAIL
    if len(negative['negative'])!=8 or any(x['off']<63 or not x['reason'] for x in negative['negative'].values()):return FAIL
    if not all(high['runs'][key+str(width)]['all_checked'] for key in ('safe','recover') for width in (1920,2560)):return FAIL
    if [z['run']['level'] for z in cycle['play']]!=['map-easy/easy','map-easy/fence','map-easy/easy']:return FAIL
    for z in cycle['play']:
        if not (z['evaluated']==z['run']['model']==tag and z['package']==cycle['package'] and
                z['run']['binary']==cycle['binary'] and z['states']==[False,True,False,True] and
                z['run']['key']=='F3' and z['inputs']>0 and max(z['x_range'],z['z_range'])>=.01 and
                z['errors']==z['off_max']==z['screen_max']==z['counts']['missed']==0):return FAIL
        frames=[f for f in z['trace'] if f[2]]
        if any(f[3]!=f[4] for f in frames):return FAIL
        picks={3,24,60,160,len(frames)}|{j for j in range(2,len(frames)+1) if frames[j-1][3]!=frames[j-2][3]}
        if picks!={r['ordinal'] for r in z['selected']}:return FAIL
        for row in z['selected']:
            f=frames[row['ordinal']-1]
            if not (f[0]==row['frame'] and f[1]==row['tick'] and f[4]==row['on']
                    and row['xy']['alpha'] and row['zp']['rgb'] and row['error']<=1
                    and (row['center']>=64 if row['on'] else row['xy']['raw'])):return FAIL
    if not paired['complete'] or set(paired['groups'])!={'easy','fence'}:return UNKNOWN
    for level in paired['groups'].values():
        if len(level['frames'])!=3 or level['identity']['model']!=tag:return FAIL
        for f in level['frames']:
            d=f['hashes']
            if not (d['X']==d['D']==d['B'] and d['T']==d['U'] and d['Z']==d['P']
                    and f['expected_max']<=1 and f['center']>=64):return FAIL
    return PASS

def hardware(reviews,tag,package):
    if not reviews:return NONE,{}
    out={}
    for kind,info in reviews.items():
        require(kind in ('speed','long') and kind==info['kind'] and info['model']==tag and
                info['package']==package,'hardware package')
        if not info['reviewed'] or info['source']!='windows-x64' or not info['valid']:
            out[kind]=UNKNOWN
        elif not info['targets']:out[kind]=FAIL
        else:out[kind]=PASS if info['native'] and info['target_adapter'] else UNKNOWN
        if kind=='speed':
            for key in ('input_to_display_ms','gpu_ms','queue_ms'):
                out[key]=PASS if info['native'] and all(
                    r['observed'].get(key) is not None for r in info['runs']) else NONE
    return combine(*(out.get(k,NONE) for k in ('speed','long','input_to_display_ms','gpu_ms','queue_ms'))),out

def decide(a,b,c,d,game,rollback,hardware_status,silver,h):
    f=combine(silver['closer'],silver['appearance'])
    e=combine(b,c,d,game,rollback,hardware_status)
    votes=dict(A=a,B=b,C=c,D=d,E=e,F=f,G=hardware_status,H=h)
    return dict(gates=votes,accepted=all(v==PASS for v in votes.values()),research=combine(a,d),
                playable=e,silver_closer=silver['closer'],silver_appearance=silver['appearance'],
                target=hardware_status)

def regression_trails(data):
    """The identity controls and actual disocclusions have different targets."""
    failures={}
    for key,b in data['sets'].items():
        rows=b['contrast']['G32']
        fields=[sign+age for age in ('1','2','3_6','7p') for sign in ('ghost','reverse')]
        failures[key]={metric:rows[metric]['mean'] for metric in fields
                       if rows[metric]['n']==8 and rows[metric]['mean']>1.e-6}
    return failures

def evaluate(verified,hardware_input=None,silver=None):
    tag=verified['model']
    manifest=read('candidate.json')
    if manifest['sha256']!=tag:
        manifest=read('evidence/candidate32.json')
    name=manifest['name']
    require(name in ('r32','r42') and manifest['sha256']==tag==sha(HERE/manifest['path']),'wrong candidate')
    suffix=name[1:]
    b=read('benefit/'+name+'.json.gz')
    g=read('geometry/evidence/'+name+'-geometry.json.gz')
    t=read('temporal/evidence/'+name+'-temporal.json.gz')
    w=read('evidence/'+name+'-windows.json')
    cy=read('evidence/'+name+'-cycle.json')
    live=read('light'+suffix+'game/lightgame.json')
    paired=read('taa/evidence/'+name+'.json')
    ctrl=read('controls/'+name+'.json.gz')
    if silver is None:silver=read('evidence/silver'+suffix+'.json')
    require(tag==b['model']==g['sha256']==t['sha256']==silver['model']==w['model']==paired['model']
            ==live['pins']['models'][name]==ctrl['config']['methods']['candidate'],'mixed evidence')
    require(live.get('live',name)==name and len(live['rows'])==9 and
            all(row['checks']['valid'] for row in live['rows']),'broken game pairing')
    failed=preservation(b,read('controls/'+name+'-pairs.json.gz'))
    trails=regression_trails(b)
    # These are known, already opened regressions. They may veto but never certify.
    B=FAIL if failed else UNKNOWN
    C=FAIL if not g['pass'] or not t['pass'] or any(trails.values()) else UNKNOWN
    D=transport(cy,read('evidence/'+name+'-negative.json'),read('evidence/'+name+'-parity.json'),
                read('high/'+name+'-high.json.gz'),paired,tag)
    restored=cy['stock']['stock'] and len(set(cy['stock']['frames']))==2 and (
        (cy['start'].get('absent') is True or cy['start'].get('removed')==cy['package']) and
        cy['removed']['removed']==cy['reinstall']==cy['rechecked']==cy['package'])
    re=read('evidence/continuity.json')
    local=PASS if restored and re['identical'] and re['final']==re['uninterrupted'] else FAIL
    H=combine(local,PASS if w['files_verified'] else FAIL,NONE if not w['powershell_51'] else UNKNOWN)
    G,detail=hardware(hardware_input,tag,w['package'])
    levels=live['aggregate']['mean']
    aa=paired['mean']
    game=FAIL if (levels[name+'_T']-levels['x_T']>.001 or aa['live']['mae']-aa['X']['mae']>.001
                  or aa['live']['mae']-aa['F']['mae']>.001 or
                  levels[name+'_L']-levels['x_L']>.001) else UNKNOWN
    opened=silver['split']=='exam' and bool(silver.get('lock'))
    if not opened or silver['measured']<8:
        silver={k:(UNKNOWN if v==PASS else v) for k,v in silver.items()}
    result=decide(PASS if verified['verified'] else FAIL,B,C,D,game,local,G,silver,H)
    result.update(light={k:levels[k] for k in ('x_T',name+'_T','s32_T','g32_T','x_N',name+'_N','x_L',name+'_L')},
                  taa={k:aa[k]['mae'] for k in ('X','F','s32','g32','live')},model=tag,package=w['package'],
                  candidate=name,linux_package=cy['package'],linux_install=local,
                  device=cy['play'][0]['driver'],equipment=detail,game_light_and_edges=game,
                  longest_active_s=max(p['credited_s'] for q in cy['play'] for p in q['active']),
                  failed_b=failed,geometry={mode:g['summary'][mode]['checks'] for mode in MODES},
                  temporal={mode:t['summary'][mode]['failed'] for mode in MODES},regression_trails=trails,
                  physical_exam_opened=False,silver_exam_opened=opened,exam_opened=opened,
                  refs=manifest['evidence'])
    return result
