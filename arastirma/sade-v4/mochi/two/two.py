"""Generate two stand-alone 2.00-only shader pairs. No host, Vulkan instance or network."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
FAST = HERE.parents[3] / 'third_party/mochizuki/windows/shaders/renodx-fast'
SCRATCH = Path('/workspace/scratch')
SILL = SCRATCH/'sill39/sill/v.comp'
SILL_ID = '9a8bfe70bcab34970bbe23c8c36079f17401de85a562c156d482ee776bc64852'
PLAN = '8dd4aa98eeeff71552e06cb2e2cf0b7dcc105c5158129b8883a05b4b9feec895'
OUT = SCRATCH/'mochi40/two'
PAIRS = ('aralik', 'rota')
SPV = ('renodx_il_sade.spv', 'renodx_il_sade_ga.spv')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


# Only the network's fresh answer goes into Kept. Reset has both measurements.
COMPOSE = '''
        const float g_here = grouped ? own_at(g_place[0]).a : 0.;
        vec3 second;
        if (grouped)
            second = estimateTwo(b.rgb, fresh, stored);
        else if (!apart)
            second = ld(1u-pc.slot,ip);
        else
            second = fresh; // no trust guide and no neighbourhood
        vec3 p = post(0u,b.rgb,b.rgb + (pc.slot==0u ? fresh : second));
        vec3 o = post(1u,p,p + (pc.slot==1u ? fresh : second));
'''


def source(name, parent=SILL):
    """Take only the ABI, shared preparation, measurement and stores of pinned V4 Sill.

    One-based closed line ranges are exact for this one input hash. No legacy
    display implementation or network result enters the prediction.
    """
    raw = parent.read_bytes()
    require(digest(raw) == SILL_ID and name in PAIRS, 'V4 source or method')
    lines = raw.decode().splitlines(True)

    def keep(a,b):
        return ''.join(lines[a-1:b])

    adapter = ('#define ARALIK 1\n' if name == 'aralik' else '') + (HERE/'display.glsl').read_text()
    text = ''.join((
        keep(1,537),                          # ABI, post, motion and history helpers
        keep(578,596), keep(600,612),         # shared alpha and age
        keep(640,657),                        # shared tile
        keep(660,665), keep(668,682), keep(684,685), keep(687,702),
        adapter,                              # sole display estimator
        keep(941,970), keep(1055,1403),       # preserve the host's step 2 dispatch
        keep(1417,1419), keep(1422,1422), keep(1425,1430),
        keep(1521,1833),                      # fill, pyramid and motion
        keep(1835,1867), keep(1869,2206),     # no second display invocation
        keep(2209,2215), keep(2217,2222),     # actual measured residual
        COMPOSE,
        keep(2559,2571), '#endif\n',         # debugging and history stores
        keep(2575,2575), keep(2581,2582)))
    require('vec4 g_raw;' in text and text.count('estimateTwo(')==2, 'adapter')
    for forbidden in ('pair_strength(', 'predict_other(', 'v4_picture(', 'joined(',
                      'wall_here(', 'display(', 'pc.strength_delta'):
        require(forbidden not in text, forbidden)
    return text


def build(output, parent=SILL, verify=False):
    require(sha(HERE/'PLAN.md') == PLAN, 'plan changed')
    names = ('glslangValidator','spirv-val')
    tools = {n: Path(shutil.which(n)).resolve() for n in names}
    record = dict(strength=2, primary=PAIRS[0], parent=SILL_ID,
                  tools={n:sha(p) for n,p in tools.items()},
                  inputs={n:sha(HERE/n) for n in ('two.py','PLAN.md','display.glsl')},
                  includes={n:sha(FAST.parent/'rdna4/include'/n) for n in
                            ('nr_style_grade.glsl','nr_style_grade_closed.glsl')},
                  generated={})
    output.mkdir(parents=True, exist_ok=True)
    for method in PAIRS:
        prod = output/method
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            tmp = Path(tmp)
            code = tmp/'v.comp'
            code.write_text(source(method,parent))
            for binary, extra in zip(SPV, ([],['-DNR_STYLE_GRADE_CLOSED']),strict=True):
                cmd = [tools[names[0]], '-V','--target-env','vulkan1.3','-DLEMMY_SADE',
                       *extra,'-I'+str(FAST),code,'-o',tmp/binary]
                subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                subprocess.run([tools[names[1]],'--target-env','vulkan1.3',tmp/binary],check=True)
            files = {p.name:sha(p) for p in sorted(tmp.iterdir())}
            require(set(files)==set(('v.comp',*SPV)), 'unexpected output')
            if verify or prod.exists():
                require(all(sha(prod/n)==h for n,h in files.items()),'staged '+method)
            else:
                tmp.rename(prod)
            record['generated'][method] = files
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parent',type=Path,default=SILL)
    p.add_argument('--out',type=Path,default=OUT)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    try:
        record=build(args.out,args.parent,args.verify)
    except subprocess.CalledProcessError as err:
        if err.stdout: print(err.stdout.decode())
        raise
    text=json.dumps(record,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
    target=HERE/'shader.json'
    if args.verify:
        require(target.read_text()==text,'compiler or inputs changed')
    else:
        target.write_text(text)
    print(text,end='')


if __name__=='__main__':
    main()
