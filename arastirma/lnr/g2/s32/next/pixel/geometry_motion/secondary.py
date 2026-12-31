"""Open diagnostics after freezing D16. Never transfer a gate from another model."""
import sys
import numpy as np
from audit_gm import G,read,require,sha,GOOD,BAD,UNK,NONE
import drive
from measure import regress,motion,borders
from frontier import frozen
from sealed import digest
import check_game
from records import regions

def regression(label):
    model=G/'models'/f'{label}.lnr'
    raw=read(G/'experiments'/f'{label}-open.json.gz')
    require(raw['model']==sha(model) and raw['regression_only'] and
            raw['sources']['replay']==sha(G/'measure/regress.py') and
            raw['sources']['gmnet']==sha(G/'gmnet.py') and raw['sources']['geometry']==sha(G/'measure/inputs.py'),
            'wrong regression')
    panels={}
    for key,p in regress.review(raw).items():
        require(all(digest(v)==digest(raw['sets'][key][k]) for k,v in p.items()),'summary mismatch')
        measures=p['summary']['Y']['values']
        panels[key]=dict(metrics={k:measures[k]['mean'] for k in ('all','moving','mat4','mat5','ghost2',
                                      'reverse2','ghost3_6','ghost7p')},joint=p['flags']['joint'],
                         veto=p['flags']['trails'])
    return panels

def compare():
    trials={}
    for path in sorted((G/'models').glob('*.lnr')):
        row=frozen(path.stem)
        trials[path.stem]=dict(model=sha(path),task=row['task'],status=NONE,
                              reason='no joint acceptance evidence',accepted=False)
    for name in ('D26b','D27a','D33b','D34','D35','D37','D38','D39','D40'):
        model=G/'models'/f'{name}.lnr'
        row=read(G/'live'/f'{name}.json.gz')
        result=drive.results(row,model)
        trials[name].update(short=result,status=result['status'],reason='single level, six frames')
    for name in ('D16','D35','D37','D38','D40'):
        if name=='D16':
            trials[name].update(status=BAD,reason='see state.json for all gates')
            continue
        panels=regression(name)
        if any(x['joint'] or x['veto'] for x in panels.values()):
            trials[name].update(status=BAD,reason='full-frame open veto')
        trials[name]['panels']=panels
    for name in ('D37','D38'):
        inspect_game(name,trials)
    label='D37'
    target=G/'models/D37.lnr'
    for kind,compute in [('motion',motion.review),('borders',borders.review)]:
        record=read(G/'experiments'/f'D37-{kind}.json.gz')
        require(record['model']==sha(target) and record['regression_only'],'different model')
        result=compute(record)
        if kind=='motion':
            require(result==record['summary'],'changed motion')
            trials[label][kind]={k:dict(zero_failures=len(v['zero_failures']),dark=v['unresolved_dark'],
                                    camera=v['camera']['peak'],passed=v['passed']) for k,v in result.items()}
        else:
            require(all(record[k]['summary']==v for k,v in result.items()),'changed shapes')
            trials[label][kind]={k:{m:v['passed'] for m,v in p.items()} for k,p in result.items()}
    more=trials[label]
    key=sha(target)
    pack=more['full']['package']
    def linked(tag):
        d=read(G/'live'/('D37'+tag+'.json.gz'))
        require(d['model']==key and d['package']==pack and d['shader']==more['full']['shader'],
                'different extra package')
        return d
    d=linked('stone')
    require(len(d['rows'])==9 and not d['failed'],'three secondary levels')
    more['extra']={k:regions([q for q in d['rows'] if q['level']==k]) for k in d['levels']}
    more['extra_support']=[[r['level'],r['geo']['D'],r['geo']['mismatch_D'],r['geo']['mismatch_V']] for r in d['rows']]
    more['high']={}
    for size in (1080,1440):
        hi=linked('x'+str(size))
        require(hi['functional_only'] and hi['ok'] and hi['cpu']['peak']<=1 and
                hi['alpha'] and hi['screen'] and hi['visible_center']>=64 and
                [hi['width'],hi['height']]==[size*16//9,size],'resolution test')
        more['high'][str(size)]=hi['visible_center']
    from scenarios.sweep import verify
    diagnostic=verify(G/'experiments/D37-sweep.json.gz',target)
    more['studio']={mode:{k+'_'+f:panel['interventions'][k][f] for k,f in
                    [('V','object'),('D','edge'),('V','reveal')]} for mode,panel in diagnostic.items()}
    from masked_pack import builder
    import zipfile
    files,meta=builder().files_for(target,label)
    archive=G/'live/D37-win.zip'
    aux=read(G/'live/D37-checked.json')
    with zipfile.ZipFile(archive) as z:
        require(not z.testzip() and sorted(z.namelist())==sorted(files) and all(z.read(k)==v for k,v in files.items())
                and aux['archive']==sha(archive) and meta['shader']==more['full']['shader']
                and aux['candidate']==meta['candidate'],'different extra archive')
    more['source_zip']=sha(archive)
    return trials

def inspect_game(label,trials):
    target=G/'models'/f'{label}.lnr'
    live=G/'live'/f'{label}.json.gz'
    pair=G/'live'/f'{label}paired.json.gz'
    data=check_game.assess(live,pair,target)
    require(data['linked'] and data['model']==trials[label]['model'],'two different trials')
    raw=read(pair)
    errors=[r['frame'] for r in raw['rows'] if r['geo']['mismatch_D'] or r['geo']['mismatch_V']]
    trials[label].update(full=data,normal=regions(raw['rows']),mismatch_frames=errors)
