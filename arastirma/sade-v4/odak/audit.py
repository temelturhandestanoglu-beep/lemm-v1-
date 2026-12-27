"""Do not promote any candidate. Store paired failures alongside all raw evidence."""
import argparse,json,subprocess
from summary import D,E,ROOT,read,write,sha,summarize,defects,phases,groups,replay

extras={'echo':'Yenileme','residual':'Kestirim','recovery':'Uyum kontrolü'}
def integrity():
    subprocess.run(['sha256sum','-c','arastirma/sade-v4/v3.sha256'],cwd=ROOT,check=True)
    for p,h in read('residualweights')['inputs'].items():assert sha(D.parent/p)==h
    assert read('residualweights')['counts']==[122880,122880]
    assert sha(D/'longrun.py')=='fa6bde5a6c830e8e10f9363066f24e3ba16cae71c9895a77fbeb765b245230e4'
    assert sha(D/'foliage.py')=='1a44dc131889b10db20be0886b3fd844bdccc79f16a7bebc976ec9f0607b6a7f'
def detail(phase,motion):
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
    items=summarize(motion,current,[phase],[extras[phase]],wire)
    failures=defects(motion,current,[phase],wire)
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
    for phase in extras:
        for name in groups[phase][1].split():
            for part in ['fit','test']:
                assert read('stills_'+phase)[part][name]==read('stills_echo')[part]['bridge']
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
