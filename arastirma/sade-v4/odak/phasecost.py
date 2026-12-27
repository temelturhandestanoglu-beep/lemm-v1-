"""Pin complete Sade shader costs to captured source, never to timing or a single path."""
import argparse,json,re,sys
from pathlib import Path
sys.dont_write_bytecode=True
import fastpair as f
import pairweight
from summary import D,E,ROOT,sha,read

FAST=ROOT/f.check.FAST
V3=FAST/'il.comp'
CONTROLS=('v3','plum','variance')
PINS={'evidence/cost-orchard.json':'8a3b53dbc5ba0c207b6c31a000d204476d3e6b2f91c8471dd787e2dc77b709c7',
      'evidence/responsecost.json':'227155d9d34e5b7af11464a2d43220e995eb5e503c713466dba8b23fcef2f2bd'}
MODES=('base','perf')
FIELDS=('math','image_reads','image_writes','barriers','branches','loads','stores','function_calls','total')
OPTIONS=dict(module='LEMMY_SADE',compiler='libshaderc.so.1',target='Vulkan 1.3 / SPIR-V 1.6',base=0,perf=2)


def output(name):
    stem=name.removesuffix('.json')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',stem):
        raise ValueError('Yalnız evidence içinde dosya adı bekleniyor')
    return E/(stem+'.json')


def sources():
    pins={k:sha(D/k)for k in (*PINS,'phasecost.py','test_phasecost.py','fastpair.py',
           '../koruma/shadercheck.py','pairweight.py','centerline.py','wallcapture.py')}
    assert all(pins[k]==v for k,v in PINS.items())
    pins[V3.relative_to(ROOT).as_posix()]=f.DIGEST(f.check.read(V3))
    assert pins[V3.relative_to(ROOT).as_posix()]==f.check.V3
    return pins


def valid(h):return isinstance(h,str)and re.fullmatch('[a-f0-9]{64}',h)is not None


def input_pins(pins):
    assert pins
    for key,code in pins.items():
        path=(D/key).resolve()
        assert not Path(key).is_absolute() and path.is_relative_to(ROOT) and valid(code)
        assert sha(path)==code,key


def snapshot(root):
    # Sadece kaynak ve ilgili iki yakalama modülü. Kalite verisini okumaz.
    record=root/'record.json'
    raw=record.read_bytes()
    data=json.loads(raw)
    input_pins(data['sources'])
    generated=data['generated']
    planned={k for k in generated if k.endswith('/v.comp')}
    actual={p.relative_to(root).as_posix()for p in root.glob('*/v.comp')}
    assert planned and planned==actual
    result=dict(record=f.DIGEST(raw),sources=data['sources'],programs={})
    files={}
    for key in sorted(planned):
        name,leaf=key.split('/')
        assert re.fullmatch('[A-Za-z0-9_-]+',name) and leaf=='v.comp'
        assert (root/name).resolve().is_relative_to(root)
        parts={}
        for item in ('v.comp','renodx_il_sade.spv','renodx_il_sade_ga.spv'):
            tag=name+'/'+item
            path=root/tag
            assert path.resolve().is_relative_to(root)
            digest=sha(path)
            assert generated[tag]==digest,tag
            parts[item]=digest
        files[name]=(root/key).read_bytes()
        assert f.DIGEST(files[name])==parts['v.comp']
        result['programs'][name]=parts
    return result,files


def manifest(paths):
    captures={}
    programs={'v3':f.check.read(V3)}
    for root in paths:
        root=root.resolve()
        label=root.name
        assert label and label not in captures,label
        info,files=snapshot(root)
        captures[label]=info
        for name,data in files.items():
            if name in programs and programs[name]!=data:
                raise ValueError('Aynı adla farklı kaynak: '+name)
            programs[name]=data
    if 'plum'not in programs:raise ValueError('Plum denetimi için weight24 dizinini de verin')
    assert f.DIGEST(programs['plum'])==f.CLEAN
    expected=pairweight.laws(programs['plum'].decode())['variance'].encode()
    assert programs.setdefault('variance',expected)==expected
    return captures,programs


def module(cc,key,raw,expected_includes):
    deps={}
    text=f.check.expand(raw.decode(),FAST.resolve(),deps).encode()
    assert deps==expected_includes
    rec=dict(source=f.DIGEST(raw),expanded=f.DIGEST(text),modes=f.compile_modes(cc,text,['LEMMY_SADE']))
    for info in rec['modes'].values():
        info['layout']=f.layout(info['interface'])
        info['interface']=f.DIGEST(json.dumps(info['interface'],separators=(',',':')).encode())
    print(key,rec['modes']['perf']['counts'],flush=True)
    return rec


def references():
    response=read('responsecost')
    assert response['controls']==read('cost-orchard')
    deps=response['records']['variance']['detail']['includes']
    assert all(f.DIGEST(f.check.read(FAST.parent/k))==v for k,v in deps.items())
    return response,deps


def collect(paths):
    pins=sources()
    captures,programs=manifest(paths)
    response,deps=references()
    cc=f.check.Compiler(OPTIONS['compiler'])
    names=(*CONTROLS,*sorted(set(programs)-set(CONTROLS)))
    records={}
    for name in names:
        rec=records[name]=module(cc,name,programs[name],deps)
        counts=rec['modes']['perf']['counts']
        rec['delta']={k:{op:counts[op]-records[k]['modes']['perf']['counts'][op]for op in FIELDS}
                      for k in CONTROLS if k in records}
    assert sources()==pins and manifest(paths)==(captures,programs)
    doc=dict(options=OPTIONS,sources=pins,includes=deps,captures=captures,records=records)
    assert verify(doc)
    return doc


def verify(doc):
    assert doc['options']==OPTIONS and doc['sources']==sources()
    response,deps=references()
    assert doc['includes']==deps and doc['captures']
    records=doc['records']
    seen=set()
    for cap in doc['captures'].values():
        assert valid(cap['record']) and cap['programs']
        input_pins(cap['sources'])
        for name,parts in cap['programs'].items():
            assert set(parts)=={'v.comp','renodx_il_sade.spv','renodx_il_sade_ga.spv'}
            assert all(valid(v)for v in parts.values())
            assert parts['v.comp']==records[name]['source']
            seen.add(name)
    assert 'plum'in seen and tuple(records)==(*CONTROLS,*sorted(seen-set(CONTROLS)))
    base=response['controls']
    for i,(name,rec)in enumerate(records.items()):
        assert valid(rec['source'])and valid(rec['expanded'])and tuple(rec['modes'])==MODES
        for mode,info in rec['modes'].items():
            assert valid(info['sha256']) and valid(info['interface'])
            assert info['bytes']>0 and info['bytes']%4==0 and info['loops']>=0
            assert set(info['counts'])==set(FIELDS)
            assert all(type(x)is int and x>=0 for x in info['counts'].values())
            assert info['layout']==records['v3']['modes'][mode]['layout']
            if name in ('v3','plum'):
                assert rec['source']==base[name]['source']
                assert {**info['counts'],'sha256':info['sha256']}==base[name][mode]
            prev=response['records'].get(name)
            if name=='plum':assert info==response['records']['variance']['detail']['full']['original'][mode]
            if prev and (name=='variance'or rec['source']==prev['source']):
                assert rec['source']==prev['source']
                assert info==prev['detail']['full']['shared'][mode]
        current=rec['modes']['perf']['counts']
        assert rec['delta']=={k:{op:current[op]-records[k]['modes']['perf']['counts'][op]for op in FIELDS}
                             for k in CONTROLS[:i+1]}
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',default='phasecost',help='evidence içindeki JSON adı')
    parser.add_argument('--check',action='store_true',help='kayıt ve varsa dizinleri karşılaştır')
    parser.add_argument('captures',type=Path,nargs='*')
    a=parser.parse_args()
    path=output(a.out)
    if a.check:
        data=json.loads(path.read_text())
        assert verify(data)
        if a.captures:assert collect(a.captures)==data
    else:
        if not a.captures:parser.error('En az bir yerel yakalama dizini gerekli')
        data=collect(a.captures)
        if path.exists():
            if json.loads(path.read_text())!=data:raise ValueError('Kayıt farklı, başka --out adı kullanın')
        else:
            with path.open('x')as dest:
                dest.write(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
    print(path.name,sha(path))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    main()
