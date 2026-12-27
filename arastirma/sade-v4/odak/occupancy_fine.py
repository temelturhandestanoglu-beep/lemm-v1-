"""Üç önceden tanımlı koşulda katkı tepesini çeyrek kodla tekrar oku."""
import occupancy_capture as c
from pathlib import Path
from summary import sha
import sys,json

CASES=('dark/walk30','dark/rise','colour/fall')

def program(src):
    text=c.instrument(src)
    start=text.index('    uint wordO=oc_frac(gap);')
    end=text.index('\n}',start)
    return text[:start]+'''    vec3 valuesO=vec3(v4_abs(localO.rgb),oc_colour(localO.rgb),oc_colour(diffO));
    return min(roundEven((4.*255.)*valuesO),vec3(255.))/255.;'''+text[end:]


def harness():
    return c.replace(c.harness(),'        selectScene(s,e);\n        const auto mask=cohort();',
                     '        if(!((s==0&&(e==walk30||e==rise))||(s==2&&e==fall))) continue;\n'
                     '        selectScene(s,e);\n        const auto mask=cohort();')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler kapalı')
    from types import FunctionType
    def copy(fn,**kwargs):
        return FunctionType(fn.__code__,dict(vars(c),**kwargs),fn.__name__)
    build=copy(c.build,instrument=program,harness=harness)
    # Aynı toplam ve cihaz denetimi, bu kez üç olgu.
    tmp=Path(c.tempfile.mkdtemp(dir=c.WORK))
    print(tmp,flush=True)
    base=Path(sys.argv[1]).resolve()
    src=Path(sys.argv[2]).resolve()
    pins=c.inputs()
    build(tmp,base,src)
    generated={str(f.relative_to(tmp)):sha(f)for f in sorted(tmp.rglob('*'))
               if f.is_file() and f.suffix in ('.cpp','.spv','.inc','.comp')}
    env={k:v for k,v in c.os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    results={}
    for net in c.NETS:
        out=tmp/(net+'.bin')
        result=c.invoke(tmp/'capture',tmp/(net+'.spv'),tmp/'larch',tmp/'observation',out,env=env)
        names=[s[7:]for s in result.splitlines()if s.startswith('DEVICE ')]
        assert len(names)==1 and 'llvmpipe' in names[0]
        sizes={}
        for line in result.splitlines():
            if line.startswith('CASE '):
                _,surface,event,count=line.split()
                sizes[surface+'/'+event]=int(count)
        assert tuple(sizes)==CASES and out.stat().st_size==36*sum(sizes.values())
        results[net]=dict(device=names[0],sizes=sizes,raw_sha256=sha(out))
        print(net,sizes,flush=True)
    assert pins==c.inputs()
    meta=dict(generated=generated,networks=results,frames=288,source=sha(Path(__file__)))
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))
