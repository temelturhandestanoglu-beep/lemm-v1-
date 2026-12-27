"""Do not promote any candidate. Store paired failures alongside all raw evidence."""
import argparse,json,subprocess,hashlib
from summary import D,E,ROOT,read,write,sha,summarize,defects,phases,groups,replay

extras={'echo':'Yenileme','residual':'Kestirim','recovery':'Uyum kontrolü','opening':'Açılma','invariant':'Toplam'}
def integrity():
    subprocess.run(['sha256sum','-c','arastirma/sade-v4/v3.sha256'],cwd=ROOT,check=True)
    for p,h in read('residualweights')['inputs'].items():assert sha(D.parent/p)==h
    assert read('residualweights')['counts']==[122880,122880]
    assert sha(D/'longrun.py')=='fa6bde5a6c830e8e10f9363066f24e3ba16cae71c9895a77fbeb765b245230e4'
    assert sha(D/'foliage.py')=='1a44dc131889b10db20be0886b3fd844bdccc79f16a7bebc976ec9f0607b6a7f'
    mask=read('gate')
    assert mask['source']==read('cost-recovery')['settle']['source']
    for p,h in mask['inputs'].items():assert sha(D/p)==h
    for net in ('base','alt'):
        for age in range(4):
            for hz in (30,45,60,90):
                key=f'{hz}/{age}'
                n,g,b,h=mask['samples'][net][key]
                n2,c,r,both=mask['split'][net][key]
                n3,new,full,gap=mask['opening'][net][key]
                assert n==n2==n3==g and g>=c>=both==b>=h>=0
                assert n>=r>=both and n>=new>=full>=0 and gap==0
                if age==1:assert new==n and c==r==0

def prune(motion,phase):
    names=groups[phase][1].split()
    base=dict(files={k:v for k,v in motion['files'].items() if not k.startswith(phase+'-')})
    for k in ('scores','steps'):
        base[k]={f:{n:v for n,v in rows.items() if n not in names}for f,rows in motion[k].items()}
    return base

def digest(obj,compact=False):
    opts=dict(separators=(',',':')) if compact else dict(indent=1,ensure_ascii=False)
    return hashlib.sha256((json.dumps(obj,allow_nan=False,**opts)+'\n').encode()).hexdigest()

def verify_new(items,bad,special,motion):
    # Independently lock all aggregate measurements from the first seven runs.
    prior=items[:29]
    assert digest(prior)=='4b80bec79e4391bee7b507588fef1acc027b52ca34c248c231fc7bee995ea2d5'
    older={i['name']:bad[i['name']]for i in prior[2:]}
    assert digest(older)=='a32517941d912394937383a3ad8a6249d09f13e69a93186f4d1214b3db775741'
    assert digest(special)=='aa0e5848b4bc32064a4f71e7a55e47a2d8126534310e0fae4c62c5d0c73cdbe6'
    names=groups['opening'][1].split()
    base=prune(motion,'opening')
    assert digest(base,True)=='c6d7fbf16548e26de33d94232ba7d0dd76bae9853cb6221014909aef8fe38ab8'
    p=read('parity_opening')
    assert p['sha256']['samples']==read('parity_recovery')['sha256']['samples']
    settled=next(r for r in prior if r['name']=='settle')
    check=special['disabled']={}
    for a,name in zip(items[29:],names,strict=True):
        assert a['name']==name
        for key in ('blindTrail','blindFluct','blindSteps','hueNew','emptyNew','transferHue','transferEmpty'):
            assert a[key]==settled[key]
        rows=p['results'][name]['disabled']
        assert len(rows)==2 and sum(s['channels']for s in rows)==1337976
        assert all(s['over_limit']==0 and s['max_rgb8']<=.0001 for s in rows)
        count=sum(s['fp16']['rounded_rgb8_changed']for s in rows)
        check[name]=dict(maximum=max(s['max_rgb8']for s in rows),count=count)
        if count:bad[name]['parity/disabled/rounding']=count

def detail(phase,motion,*,collect_rejected=False):
    current=read('blind_'+phase)
    assert current['controls_sha256']==sha(E/'blind-controls.json') and len(current['cases'])==48
    for p,h in current['candidates'].items():assert sha(D/p)==h
    control=read('blind-controls')
    assert current['cases'].keys()==control['cases'].keys()
    for key,case in current['cases'].items():
        ref=control['cases'][key]
        assert ref['counts']==case['counts']
        for code in ('raw','fp16_rgb8'):
            for k,v in ref[code].items():
                a=case[code][k]
                assert v==(a[:2] if isinstance(v,list) else a)
    wire=read('transfer_'+phase)
    failures=defects(motion,current,[phase],wire)
    items=summarize(motion,current,[phase],[extras[phase]],wire,
                    rejections=failures if collect_rejected else None)
    for row in items[2:]:
        if row['roundedDiff']:failures[row['name']]['parity/rounding']=row['roundedDiff']
    return items,failures

def record(special,bad):
    def inc(name,field,n):
        if name not in ('V3','shield') and n:bad[name][field]=n
    novel=read('novel_echo')
    assert novel['novel'] and novel['seed']==619804 and novel['bank']!=read('transfer_echo')['bank']
    assert novel['names']==read('transfer_echo')['names']
    for p,h in novel['inputs'].items():assert sha(D/p)==h
    for mode in ('normal','isolated'):
        assert novel[mode]['cases']==2304
        for ref in ('raw/hue','raw/empty','fp16_rgb8/hue','fp16_rgb8/empty'):
            for col in ('new_over1','step_worse','peak_step_worse'):
                for name,n in zip(novel['names'],novel[mode][ref][col],strict=True):
                    inc(name,'novel/'+mode+'/'+ref+'/'+col,n)
    special['novel']={name:[novel['normal']['fp16_rgb8/'+k]['new_over1'][i]for k in ['hue','empty']]
                      for i,name in enumerate(novel['names'])}
    long=special['camera']={}
    for source in ('longrun','longrun_residual','longrun_recovery'):
        data=read(source)
        assert data['frames']==43200 and len(data['cases'])==32
        for p,h in data['sha256'].items():assert sha(D/p.removeprefix('candidate/0/'))==h
        for j,name in enumerate(data['names']):
            row={}
            for key,values in data['groups'].items():
                row[key]={}
                for col,stats in values.items():
                    row[key][col]={k:v[j]for k,v in stats.items()}
                    inc(name,'camera/'+key+'/'+col,stats['worse'][j])
            if name in long:assert long[name]==row
            long[name]=row
    plants=special['foliage']={}
    for series in ['residual','recovery']:
        data=read('foliage' if series=='residual' else 'foliage_recovery')
        assert len(data['cases'])==64
        assert data['names']==['V3','shield','arc','bridge',*groups[series][1].split()]
        for p,h in data['sha256'].items():assert sha(D.parent/p)==h,p
        for j,name in enumerate(data['names']):
            row={}
            for code,entries in data['overall'].items():
                for col,stats in entries.items():
                    if isinstance(stats,dict):
                        inc(name,'foliage/'+code+'/'+col,stats['worse'][j])
                        if code=='fp16_rgb8':row[col]={k:v[j]for k,v in stats.items()}
                    elif code=='fp16_rgb8':row[col]=stats[j]
            if name in plants:assert row==plants[name]
            plants[name]=row
    again=read('returning')
    assert len(again['cases'])==again['summary']['n']==192
    assert again['controls']=='bb3414143b902c9514edd5795326f82fcc6db52cf2e5107046bff6b46ecb4492'
    assert again['sha256']['returning.py']=='8333cd48cfd0b3086c779d0373d4bfc81a5124c87884beebbc79c9bd578f6057'
    for p,h in again['sha256'].items():assert sha(D/p)==h
    special['returning']={}
    for j,name in enumerate(again['names']):
        row=special['returning'][name]={}
        for code in ('raw','fp16_rgb8'):
            for col,stats in again['summary'][code].items():
                inc(name,'returning/'+code+'/'+col,stats['worse'][j])
                if code=='fp16_rgb8':row[col]={k:v[j]for k,v in stats.items() if isinstance(v,list)}
    ages=read('age')
    assert ages['matches']==1728 and ages['names'][-1]=='reset'
    for p,h in ages['sha256'].items():assert sha(D/p)==h
    for p,h in read('scope')['inputs'].items():assert sha(D/p)==h
    wall=read('blind_recovery')
    for k,case in ages['cases'].items():
        for code,values in case.items():
            for key,nums in values.items():
                assert abs(nums[-1]-wall['cases'][k][code][key][2])<1.e-10

def diagonal_metrics(bad,results):
    for name,data in results.items():
        if name not in bad:continue
        for key,stat in data.items():
            if stat['losses']:bad[name]['local_diagonal/'+key]=len(stat['losses'])

def ninth(items,bad,special,motion):
    import transitions,repeatdiag
    previous=prune(motion,'invariant')
    verify_new(items[:33],bad,special,previous)
    import diacheck
    special['diagonal']=diacheck.check()
    diagonal_metrics(bad,special['diagonal'])
    assert digest(items[:33])=='1814aed6dbcc248e3a6fdccca473ac9ec32869f9512fac72d39cd6f06d105629'
    assert digest(previous,True)=='9cddb40501c25e7db8b7cab36abd258d553482aabd58b62554ec6dbd0adead62'
    assert digest(special)=='7530246a0b74a15fce335da050bf12bcdbda79d3e180ca5837344272026fd51a'
    assert digest({r['name']:bad[r['name']]for r in items[2:33]})=='310185a4bfd6d981a83f2a6eacb69494a9624e3273dcdb19f612f6103ed9a27e'
    assert transitions.table() in (D/'ATTRIBUTION.md').read_text()
    special['transitions']=transitions.check()
    newly=repeatdiag.verify(read('diagonal_invariant'))
    diagonal_metrics(bad,newly)
    special['diagonal'].update(newly)
    data=read('splitprobe')
    assert data['size']==65536 and data['seed']==950313
    for path,sh in data['inputs'].items():assert sha(D/path)==sh
    p=read('parity_invariant')
    assert p['sha256']['base']==sha(D/'parity.py')
    assert p['sha256']['coefficients']==sha(E/'invariantweights.json')
    assert p['sha256']['basis']==sha(D/'invarianttrain.py')
    assert p['sha256']['limit']==sha(D/'echomodel.py')
    assert [r['name']for r in items[33:]]==list(data['results'])==list(newly)
    for name,row in data['results'].items():
        for k in ('redistribute','slot_and_gap'):
            assert row[k]['n']==65536 and row[k]['raw_changed']==row[k]['new']==row[k]['peak']==0
        for k,n in [('same_code',65536),('common',40479)]:
            s=row[k]
            assert s['n']==n and 0<=s['dark']<=s['new']<=s['raw_changed']<=n
            if s['new']:bad[name]['split_probe/'+k]=s['new']
    analysis=read('limiter')
    for p,h in analysis['inputs'].items():assert sha(D/p)==h
    assert analysis['cases'].keys()==data['results'].keys()
    for name,rec in analysis['cases'].items():
        stat=rec['all']
        assert stat['with_reach']==rec['gpu_count']==data['results'][name]['same_code']['new']
        assert stat['with_reach']==stat['without']+stat['added']-stat['removed']
        assert rec['example']['limited']==data['results'][name]['same_code']['worst']['out']
    special['limiter']=analysis['cases']
    special['splitprobe']=data['results']

def run(only_echo=False):
    integrity()
    selected=['echo'] if only_echo else list(extras)
    motion=json.loads(json.dumps(replay(phases+selected),allow_nan=False))
    assert len(motion['files'])==2*(4+len(selected))
    assert all(r['negative']==9 for r in motion['files'].values())
    previous=read('motion')
    for f,v in previous['files'].items():assert motion['files'][f]==v
    for field in ('scores','steps'):
        for k,data in previous[field].items():
            for name,row in data.items():assert motion[field][k][name]==row
    items=summarize(motion,read('blind'))
    bad=defects(motion,read('blind'))
    assert items==read('summary') and bad==read('regressions')
    for r in items[2:]:
        if r['roundedDiff']:bad[r['name']]['parity/rounding']=r['roundedDiff']
    for phase in selected:
        rows,failures=detail(phase,motion)
        assert rows[:2]==items[:2] and not failures.keys()&bad.keys()
        items+=rows[2:]
        bad.update(failures)
    assert len(items)==17+4*len(selected) and len(items)==len(bad)+2
    if only_echo:return
    special={}
    record(special,bad)
    for phase in ('echo','residual','recovery'):
        for name in groups[phase][1].split():
            for part in ['fit','test']:
                assert read('stills_'+phase)[part][name]==read('stills_echo')[part]['bridge']
    ninth(items,bad,special,motion)
    write('all',items)
    write('extended',special)
    write('all_regressions',bad)
    (E/'all_motion.json').write_text(json.dumps(motion,allow_nan=False,separators=(',',':'))+'\n')
    print('Candidates with regressions',sum(bool(k)for k in bad.values()),'of',len(bad))
    print('Missing real NVIDIA and physical RX 9070 XT validation. No acceptance.')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--echo-only',action='store_true')
    parser.add_argument('--require-clean',action='store_true')
    args=parser.parse_args()
    run(args.echo_only)
    if args.require_clean:raise SystemExit('No hardware certificate. V3 retained.')
