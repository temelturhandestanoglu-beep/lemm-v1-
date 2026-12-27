"""Generate the 1.00-only one-chain experiment from the pinned V4 Sill copy."""
from pathlib import Path
import hashlib,json,os,re,subprocess
D=Path(__file__).resolve().parent
LAB=Path('/workspace/scratch/mochi40')
SILL=LAB.parent/'sill39/sill/v.comp'
PIN='9a8bfe70bcab34970bbe23c8c36079f17401de85a562c156d482ee776bc64852'
OUT=LAB/'stream42'
FAST=D.parents[3]/'third_party/mochizuki/windows/shaders/renodx-fast'
NAMES=('renodx_il_sade.spv','renodx_il_sade_ga.spv')

def check(v,why):
    if not v:raise ValueError(why)

def sha(path):
    check(path.is_file() and not path.is_symlink(),'file')
    return hashlib.sha256(path.read_bytes()).hexdigest()

def generate(src):
    check(hashlib.sha256(src.encode()).hexdigest()==PIN,'unexpected source')
    def replace(old,new,count=1):
        nonlocal src
        check(src.count(old)==count,'missing marker '+old)
        src=src.replace(old,new)
    # No accumulated first-pass response enters the current network call, including
    # mode 4 which can rewrite the slot-1 input after a visibility hole was filled.
    replace('if (i < pc.slot) z = post(i, z, z + v);','// keep the original frame')
    replace('if (i < pc.slot) z = post(i, z, z + trust * v);','// keep the original frame')
    replace('if (pc.slot != 0u) z = post(0u, z, z + trust * one.rgb);','// keep the original frame')
    # Stored measurement belongs to the preceding physical frame, on the opposite slot.
    replace('''if (pc.slot != 0u) h = post(0u, h, h + g_stood[0].rgb);   // (a pair: only the first can be before it)
            h += g_stood[pc.slot & 1u].rgb;''',
            'h += g_stood[1u - pc.slot].rgb;')
    replace('h+=LEAD_HISTORY*vec3(abs(prior_lead)<.5?prior_lead:0);','// no display correction enters history')
    start=src.index('        vec3 first = g_first, o = g_both,')
    stop=src.index('        // (flags & 262144, research',start)
    check('V4_ROUTE' in src[start:stop] and 'pair_strength(' in src[start:stop],'missing display route')
    src=src[:start]+'''        // Fixed 1.00. No extrapolation, temporal softening or second contribution.
        precise vec3 o = post(0u, b.rgb, a.rgb);
#endif
'''+src[stop:]
    return src

def build():
    source=SILL.read_text()
    new=generate(source)
    check(OUT.resolve()==OUT and not OUT.exists(),'private new folder')
    OUT.mkdir()
    path=OUT/'tekakis.comp'
    path.write_text(new)
    report=dict(program=sha(Path(__file__)),sill=sha(SILL),source=sha(path),bindings={},
                compiler=subprocess.check_output(['glslangValidator','--version'],text=True).splitlines()[0])
    env=dict(os.environ,TMPDIR=str(OUT))
    for i,name in enumerate(NAMES):
        dest=OUT/name
        flags=['-DNR_STYLE_GRADE_CLOSED'] if i else []
        subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3','-DLEMMY_SADE',*flags,
                        '-I'+str(FAST),path,'-o',dest],check=True,env=env)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',dest],check=True)
        report['bindings'][name]=sha(dest)
    with (OUT/'build.json').open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(report)

if __name__=='__main__':build()
