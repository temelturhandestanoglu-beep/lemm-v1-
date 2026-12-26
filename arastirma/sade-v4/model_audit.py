"""Sade V4 · audit RDNA4 package identities and native model extents, without a GPU.

Run from a trusted 08e6440e project checkout. Inputs and checkout stay read-only.
Default runs the plan probe. Add one or more local full installer ZIPs for actual
model checks. Temporary model files are private to the upstream CPU test.
"""
import argparse
from collections import Counter
import contextlib
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.dont_write_bytecode = True
BASE = 'dlssnr-amd/'
FAMILIES = {
    'small': ('dlssnr-small.bin', 'CC_SMALL_FP8', 255, 41,
              '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
              'd0e0a91cb3b399dbc006805b4a17ec63141d27f71922a031383c9909216d2829'),
    'silver': ('dlssnr.bin', 'CC_SILVER_AARDWOLD', 599, 84,
               '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
               'b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649'),
}
SADE = {BASE+'shaders/renodx/renodx_il_sade'+suffix+'.spv': digest for suffix, digest in [
    ('', '9ecd609fc2ba1fd06f8493d9cf26c4a6bbeb75ae5aaa8f8eadfe6f066fd03aea'),
    ('_ga', '78e55fef997a982fb842a45b918936c5079236b29384e2043649476e4c159e71')]}
CASES = [(640,384), (1280,720), (1705,960), (1708,960), (1920,1080), (2560,1440), (3840,2160)]
EXPECTED = ['640x384', '1344x768', '1728x960', '1728x960', '1920x1152', '2560x1472', '3840x2176']
ORDER = ['silver', 'small', 'small_optimized', 'silver_optimized']

# Compile the real scheduler. The flag in nr_runtime.cpp is true only for optimized Silver.
CPP = r"""
#include "nr_native_plan.hpp"
#include <algorithm>
#include <iostream>
#include <stdexcept>
int main() {
    unsigned w,h;
    while (std::cin >> w >> h) {
        for (int n : {0,1,2,3}) {
            auto model = n==1||n==2 ? nr::NetworkModel::SmallFp8 : nr::NetworkModel::SilverAardwold;
            try {
                auto plan=nr::make_native_plan(w,h,model,n==3);
                std::cout << plan.width << 'x' << plan.height << ':'
                          << std::count(plan.text.begin(), plan.text.end(), '\n') << ' ';
            } catch (const std::invalid_argument&) {std::cout << "invalid ";}
        }
        std::cout << '\n';
    }
}
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def negative(test, expected):
    try:
        test()
    except ValueError as e:
        if expected not in str(e):
            raise
    else:
        raise RuntimeError('negative control accepted: ' + expected)


def run(cmd, env, **opts):
    return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, env=env, **opts).stdout


def plan(root, tmp, env):
    core = root/'third_party/mochizuki/windows/src/core'
    source = (core/'nr_runtime.cpp').read_text(encoding='utf8')
    for fragment in ('make_native_plan(mw, mh, network, optimized)',
                     'network == NetworkModel::SmallFp8 ? kPostBlendScaleSmallFp8 : kPostBlendScale',
                     'if (v == 3) {'):
        require(fragment in source, 'review network selection in nr_runtime.cpp')
    scales = dict(re.findall(r'constexpr float kPostBlendScale(SmallFp8|) = ([0-9.]+)f;', source))
    require(scales == {'': '0.73974609375', 'SmallFp8': '0.76708984375'}, 'blend scale changed')
    exe = tmp / ('extent.exe' if os.name == 'nt' else 'extent')
    run(['g++','-std=c++17','-O2','-I',str(core),str(core/'nr_native_plan.cpp'),
         '-x','c++','-','-o',str(exe)], env, input=CPP)
    sweep = [(w,h+d) for w,h in CASES for d in range(-64,65)]
    invalid = [(0,1),(1,0),(16385,1),(1,16385)]
    tests = sweep + invalid
    rows = run([str(exe)], env, input=''.join(f'{w} {h}\n' for w,h in tests)).splitlines()
    require(len(rows)==len(tests), 'incomplete scheduler output')
    sizes = {}
    different = 0
    for pair, line in zip(tests,rows):
        values = line.split()
        if pair in invalid:
            require(values == ['invalid']*4, 'bad source extent accepted')
            continue
        require(len(values)==4, 'incomplete network coverage')
        dims = []
        for item,n in zip(values,(152,76,76,152)):
            wh, count = item.split(':')
            w,h = map(int,wh.split('x'))
            require(w>=pair[0] and h>=pair[1] and int(count)==n, 'plan shrank or missed rows')
            dims.append(wh)
        require(dims[1]==dims[2]==dims[3], 'alignment changed')
        different += dims[0]!=dims[3]
        if pair in CASES:
            target = EXPECTED[CASES.index(pair)]
            standard = '1920x1088' if pair==(1920,1080) else target
            require(dims==[standard,target,target,target], 'reference extent changed')
            sizes['%dx%d'%pair] = dict(zip(ORDER,dims))
    return {'checked_calls':len(tests)*4, 'invalid_calls_rejected':4*len(invalid),
            'aligned_pairs_differ_silver':different, 'source_pairs':len(sweep),
            'model_scale':1, 'working_extents':sizes, 'plan_rows':dict(zip(ORDER,[152,76,76,152])),
            'post_blend_scale':{'silver':float(scales['']),'small':float(scales['SmallFp8'])}}


def index(blob, is_delta):
    magic = b'NRXDIFF1' if is_delta else b'NRMODEL1'
    p = 12 if is_delta else 16
    require(len(blob)>=p and blob[:8]==magic, 'header')
    count = struct.unpack_from('<I',blob,8)[0]
    out = {}
    for _ in range(count):
        require(p+4<=len(blob), 'short record')
        n = struct.unpack_from('<I',blob,p)[0]
        p += 4
        require(n and p+n+(8 if is_delta else 16)<=len(blob),'name length')
        key = blob[p:p+n].decode('ascii')
        require(key not in out,'duplicate tensor')
        p += n
        if is_delta:
            size = struct.unpack_from('<Q',blob,p)[0]
            p += 8
            pos = p
            p += size
        else:
            pos,size = struct.unpack_from('<QQ',blob,p)
            p += 16
        require(size and pos+size<=len(blob),'tensor excess')
        out[key] = (pos,size)
    if is_delta:
        require(p==len(blob),'trailing data')
    else:
        for pos,size in sorted(out.values()):
            require(pos>=p,'overlapping model ranges')
            p = pos+size
    return out


def material(model, delta, wanted):
    # Replay only reviewed RDNA4 entries, no export of the source or resulting weights.
    base = index(model,False)
    edits = index(delta,True)
    graph = bytearray(model)
    changed = 0
    for k,(dpos,n) in edits.items():
        require(k in base and base[k][1]==n,'wrong family')
        pos,_ = base[k]
        patch = delta[dpos:dpos+n]
        changed += len(patch)-patch.count(0)
        graph[pos:pos+n] = bytes(a^b for a,b in zip(model[pos:pos+n],patch))
    require(sha256(graph).hexdigest()==wanted,'target mismatch')
    return dict(entries=len(base), delta_entries=len(edits), changed_bytes=changed,
                optimized_sha256=wanted)


def audit(path, tmp, env, root, r4):
    out = {}
    with ZipFile(path) as z:
        raw_names = z.namelist()
        relevant = {**r4.FILES, **SADE, **{BASE+v[0]:v[4] for v in FAMILIES.values()}}
        seen = Counter(n.replace('\\','/').casefold() for n in raw_names)
        for n in relevant:
            require(seen[n.casefold()]==1 and n in raw_names,'ambiguous or missing '+n)
            require(z.getinfo(n).file_size<=150_000_000, 'unexpected size')
        with contextlib.redirect_stdout(io.StringIO()):
            r4.verify_files(raw_names,z.read)
        for n,digest in relevant.items():
            data = z.read(n)
            require(sha256(data).hexdigest()==digest,'wrong file '+n)
            if n not in SADE:
                target = tmp/n
                target.parent.mkdir(exist_ok=True,parents=True)
                target.write_bytes(data)
            del data
        for family,(file,tag,entries,edits,pin,target) in FAMILIES.items():
            name = BASE+'aco/r4-'+family+'/'+tag+'_OPTIMIZED'
            delta = z.read(name+'.delta')
            require(z.read(name+'.bin.sha256').split()[0].decode()==target,'target identity')
            model = z.read(BASE+file)
            info = material(model, delta, target)
            require(info['entries']==entries and info['delta_entries']==edits,'unexpected entry counts')
            info['base_sha256'] = pin
            info['block_routes'] = z.read(BASE+'aco/r4-'+family+'/shaders/block-routes.txt').decode().splitlines()
            out[family] = info
            bad = bytearray(delta)
            bad[-1] ^= 1
            negative(lambda: material(model,bad,target),'target mismatch')
            negative(lambda: index(delta[:-1],True),'tensor excess')
            negative(lambda: index(delta+b'X',True),'trailing data')
            negative(lambda: index(delta[1:],True),'header')
            negative(lambda: index(model[:12],False),'header')
            negative(lambda: material(model,delta,'0'*64),'target mismatch')
            del model
    # Compile real MakeWeights and PrepareRdna4 against the full installed asset subset.
    txt = run([sys.executable,'-B',str(root/'tests/lemmylevni2/rdna4_219.py'),
               str(tmp),str(tmp/BASE)],env)
    for row in FAMILIES.values():
        require('PASS '+row[5]+' generated/cached' in txt,'production hash missing')
    require('PASS 320 INI' in txt,'preflight absent')
    out.update(negative_cases=12,rdna4_reviewed_assets=len(r4.FILES),sade_v3_shader_pins=SADE,
               cpu_preflight='passed, including damaged writes, records, routes, cache and missing shader')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('packages',nargs='*',type=Path)
    args = p.parse_args()
    root = args.root.resolve()
    sys.path.insert(0,str(root/'tools'))
    import rdna4_219 as r4
    require(sha256((root/'tools/rdna4_219.tsv').read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            =='5d4e1988593f3b991181c1335da8eb4372b0b1aae3347404c86a0bb101c6daed','inventory')
    env = {k:v for k,v in os.environ.items() if not k.startswith(('NR_','DLSSNR_','PYTHONOPTIMIZE'))}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        env['TMPDIR'] = str(tmp)
        report = {'plan':plan(root,tmp,env),'gpu_inference':False,'game':False}
        txt = run([sys.executable,'-B',str(root/'tests/lemmylevni2/rdna4_modes219.py')],env)
        require('400 switches, 800 frames OK' in txt,'mode gate')
        report['cpu_mode_test'] = txt.strip()
        results = [audit(path,tmp,env,root,r4) for path in args.packages]
        if results:
            require(all(r==results[0] for r in results),'different audited paths')
            report['per_package'] = results[0]
            report['packages'] = [p.name for p in args.packages]
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
