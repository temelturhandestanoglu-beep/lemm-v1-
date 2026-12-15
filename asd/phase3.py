"""Synthetic coverage experiment: same shaders, disjoint graphics-state profiles."""
from pathlib import Path
import shutil
from compare import fingerprints, ids, keys, rows
from experiment import TARGETS, lab, inventory, run, soc, plugin
from states import verify_states

SIZES = {'full':128, 'single':8, 'a':32, 'b':32, 'partial':16, 'hint':64, 'compute':64}
FAILURES = []


def check(ok, reason):
    if not ok:
        print('C FAILED', reason)
        FAILURES.append(reason)


def checked(*args):
    rc, out, _ = run(*args)
    if rc:
        raise RuntimeError(f'{args[0]} rc={rc}')
    return out


def generate(label, count):
    name = 'c-' + label
    src = Path(name + '.sodb')
    checked(lab, 'states', label, src)
    checked(soc, 'checkpoint-db', src)
    app = checked(soc, 'get-identity', src)
    check('10ee162c-3c8b-477e-9a53-548b4876bad5' in app.lower(), (name, 'SODB identity'))
    inventory(src)
    copy = Path(name + '-read.sodb')
    shutil.copy2(src, copy)
    seen = checked(lab, 'inspect', copy)
    check(f'replay seen={count} read={count} created={count} failed=0' in seen, (name, 'WARP'))
    if label == 'full':
        for t in ('pipeline_states','render_target_formats','depth_stencil_descs','blend_descs',
                  'render_target_blend_descs'):
            print('C SCHEMA', t, [x[1] for x in rows(src,f'PRAGMA table_info({t})')])
        try:
            verify_states(src)
        except Exception as e:
            check(False, f'State matrix verification: {e}')
    for target, (version, family, abi) in TARGETS.items():
        dest = Path(f'{name}-{target}.psdb')
        if dest.exists():
            raise RuntimeError('Output already exists')
        rc, out, seconds = run(soc, 'compile', '--plugin', plugin(version), '--adapter-family',
                               family, '--abi', abi, src, dest)
        size = inventory(dest)
        check(rc == 0 and size and f'Create PSO: {count} (0 failed)' in out, (name, target, 'compilation'))
        unique = len(keys(name, target))
        check(rows(dest,'PRAGMA quick_check') == [('ok',)], (name,target,'integrity'))
        check(rows(dest, 'SELECT count(DISTINCT keyid) FROM vals WHERE length(value)>0') == [(unique,)],
              (name,target,'empty values'))
        link = rows(dest, 'SELECT count(*),count(DISTINCT g.groupkeyid),count(DISTINCT g.valuekeyid) '
                          'FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid JOIN keys b ON b.keyid=g.valuekeyid')
        check(link == [(count, count, unique)], (name,target,'group links',link))
        print(f'C BUILD {label} {target} input={count} keys={unique} bytes={size} seconds={seconds:.4f}')


def compare(label, get):
    data = {k:get('c-'+k) for k in SIZES if k!='compute'}
    check(not data['a'] & data['b'] or label!='SODB', 'SODB profiles must be disjoint')
    check(data['partial'] <= data['a'], (label,'partial source'))
    for k, v in data.items():
        check(v <= data['full'], (label, k,'outside full state set'))
    for profile in ('a','b'):
        wanted = data[profile]
        # Expected coverage is an independent check of the deliberately constructed
        # two profiles. These are NOT predictions about a commercial title.
        expected = {'a': dict(single=2,partial=16,hint=32,a=32,b=0,full=32),
                    'b': dict(single=2,partial=0,hint=0,a=0,b=32,full=32)}
        check(len(wanted)==32,(label,profile,'profile size'))
        for source in ('single','partial','hint','a','b','full'):
            offer = data[source]
            common = wanted & offer
            check(len(common) == expected[profile][source], (label, profile, source, len(common)))
            print(f'C MATRIX {label} profile={profile} source={source} wanted={len(wanted)} '
                  f'provided={len(offer)} common={len(common)} missing={len(wanted-offer)} extra={len(offer-wanted)}')


def main():
    print('C START')
    for label, count in SIZES.items():
        generate(label, count)
    original = fingerprints('c-full')
    check(len(original) == 16, 'eight VS/PS pairs')
    for k in ('a','b','partial','single','hint'):
        check(original == fingerprints('c-'+k), (k,'shader content changed'))
    check(len(fingerprints('c-compute')) == 64, 'compute programs')
    print('C SHADERS unique', len(original), 'identical across graphics profiles')
    compare('SODB', ids)
    for target in TARGETS:
        compare(target,lambda name: keys(name, target))
        full = { (key,kind):value for key,kind,value in rows(f'c-full-{target}.psdb',
            'SELECT k.key,v.type,v.value FROM keys AS k JOIN vals AS v ON k.keyid=v.keyid') }
        for mode in ['single','partial','hint','a','b']:
            blobs = rows(f'c-{mode}-{target}.psdb',
                'SELECT k.key,v.type,v.value FROM keys AS k JOIN vals AS v ON k.keyid=v.keyid')
            common = sum(full.get((k,t)) == v for k,t,v in blobs)
            print(f'C PAYLOAD {target} {mode} total={len(blobs)} identical={common}')
            check(len(blobs) == 2*SIZES[mode] and common==len(blobs), (target,mode,'opaque value comparison'))
    print('C PROBE synthetic only')
    for mode,path,allowed in [('warp','-',(0,11,13)),('warp','c-full-RDNA4.psdb',(11,12,15)),
                              ('amd','-',(10,))]:
        rc, out, _ = run(lab,'probe',mode,path,TARGETS['RDNA4'][2])
        print('C DEVICE',mode,path,'rc',rc)
        check(rc in allowed,(mode,path,rc))
    print('C REQUIRED FAILURES', FAILURES)
    return int(bool(FAILURES))


if __name__ == '__main__':
    raise SystemExit(main())
