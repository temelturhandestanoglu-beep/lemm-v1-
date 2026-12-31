"""Pixel protocol bound to the source ZIP and a separate physical review."""
from pathlib import Path
import argparse,re
if __package__:
    from audit import windows_audit as base
else:
    import windows_audit as base

HEADER,SIZES,canonical,digest=base.HEADER,base.SIZES,base.canonical,base.digest
file_sha,json_file,seal,request=base.file_sha,base.json_file,base.seal,base.request
PROTOCOL=dict(name='pixel-1',reference='A',order='AB BA AB',warmup=120,
              minimum_seconds=120,progressing_ticks=1000,fps=60,p99_ms=16.667,
              long_seconds=1800,allowed_regression=0,comparison='per pair, B minus A',
              precision='raw ns intervals, direct latency in ms; no tolerance',
              units=dict(fps='1/s',low1='1/s',over='count',clusters='count',
                         worst_ms='ms',p99_ms='ms',input_to_display_ms='ms'))

def make_plan(spec,package,settings,campaign,kind='speed',source='synthetic'):
    base.require(spec['format']=='LNG3' and spec['version'] in (15,17,18,19,20,21)
        and spec['fg'] is False and spec['history'] is False and spec['precision']=='FP32'
        and spec['toggle']=='F3' and spec['default_on'] is False
        and settings['vsync']==settings['fps_cap']==0,'pixel identity')
    return base.make_plan(spec,package,dict(settings,pixel=PROTOCOL),campaign,kind,source)

def validate(plan):
    base.validate_plan(plan)
    expected=make_plan(**{k:plan[k] for k in ('spec','package','settings','campaign','kind','source')})
    base.require(canonical(expected)==canonical(plan),'stale protocol')

def comparison(a,b):
    changes={k:(b[k]-a[k] if a.get(k)!=None and b.get(k)!=None else None) for k in PROTOCOL['units']}
    worse=[k for k,v in changes.items() if v is not None and (v<0 if k in ('fps','low1') else v>0)]
    clear=None if None in changes.values() else not worse
    return dict(B_minus_A=changes,worse=worse,zero_loss=False if worse else clear)

def adapter(obs):
    return bool(obs.get('physical') is True and obs.get('vendor_id')==0x1002 and
                re.search(r'\bRX\s*9070\s*XT\b',str(obs.get('adapter','')),re.I))

def collector(folder,plan,run):
    """Check provenance of the external data linked from the process seal."""
    monitor=json_file(folder/'monitor.json')
    side=folder/'independent.json'
    external=json_file(side)
    base.require(monitor['collector']==file_sha(side) and
        run['files']['monitor.json']==file_sha(folder/'monitor.json'),'collector digest')
    base.require(external['pid']==run['pid'] and external['session']==run['session']
        and external['plan']==digest(plan) and external['start_ns']==run['start_ns']
        and external['adapter_luid']==plan['settings']['adapter_luid'],'collector session')
    for key in ('training','build','other_game','gpu_errors','black_frames','freezes',
                'resource_leaks','load','reentry','vram_allocations','input_to_display_ms',
                'latency_method','gpu_ms','queue_ms'):
        base.require(canonical(monitor.get(key))==canonical(external.get(key)),key)
    out=run['observed']
    complete=(out['complete'] and out['target_adapter'] and adapter(monitor)
              and out['vram_covered'] and all(out[k] is not None for k in
              ('gpu_ms','queue_ms','input_to_display_ms')))
    if run['role'] in ('continuous','cycle'):
        complete=complete and all(external.get(k) is False for k in
            ('queue_growth','stale_resources','device_loss'))
    return bool(complete)

def audit_suite(root,plan,trusted_ledger_sha=None):
    validate(plan)
    result=base.audit_suite(root,plan,trusted_ledger_sha)
    sessions=result['runs']
    for row in sessions:
        try:
            row['pixel_monitor']=collector(Path(root)/row['session'],plan,row) if row['valid'] else False
        except (ValueError,OSError,TypeError,KeyError,IndexError,OverflowError):
            row['pixel_monitor']=False
        row['native']=bool(row['native'] and row['pixel_monitor'])
    result['native']=result['target_adapter']=bool(result['native'] and all(r['native'] for r in sessions))
    pairs=[]
    if plan['kind']=='speed':
        for i in range(0,len(sessions),2):
            off,on=sorted(sessions[i:i+2],key=lambda v:v['role'])
            if not (off['valid'] and on['valid']):continue
            def values(row):
                return dict(row['summary'],input_to_display_ms=row['observed']['input_to_display_ms'])
            pairs.append(dict(A=off['session'],B=on['session'],**comparison(values(off),values(on))))
    result.update(strict_pairs=pairs,protocol=PROTOCOL,
                  zero_loss=(all(p['zero_loss'] is True for p in pairs)
                             if result['native'] and len(pairs)==6 else None))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('home',type=Path)
    p.add_argument('plan',type=Path)
    p.add_argument('--independent-ledger')
    a=p.parse_args()
    report=audit_suite(a.home,json_file(a.plan),a.independent_ledger)
    print(canonical(report).decode())
    raise SystemExit(0 if report['native'] else 3 if report['targets'] else 2)
