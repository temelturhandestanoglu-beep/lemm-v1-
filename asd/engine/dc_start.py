"""Balanced process pairs for ordinary solid startup, not the debug wireframe path."""
from itertools import permutations
import re
from statistics import median
import subprocess
from dc_plan import need

MODES=('direct','bytecode','states')


def orders():
    base=list(permutations(MODES))
    return base+base[::-1]


def stats(samples,mode):
    need(len(samples)==len(orders()) and mode in MODES,'measurement count')
    for sample in samples:
        need(set(sample)==set(MODES) and all(a>=0 and b>0 for a,b in sample.values()),
             'invalid measurement')
    totals=[sum(s[mode]) for s in samples]
    return dict(prep=median(s[mode][0] for s in samples),
                call=median(s[mode][1] for s in samples),
                total=median(totals),
                total_change=median(100*(sum(s[mode])/sum(s['direct'])-1) for s in samples))


def run(work):
    samples=[]
    for order in orders():
        times={}
        for mode in order:
            result=subprocess.run([work/'dc_oracle.exe',mode],cwd=work,timeout=45,
                                  stdout=subprocess.PIPE,check=True)
            line=result.stdout.decode('ascii').strip()
            print(line)
            match=re.fullmatch(r'DC_START mode=(\w+) prep_ns=(\d+) call_ns=(\d+) '
                               r'compiler=(\d+) early=(\d+) live=(\d+) hits=(\d+)',line)
            need(match and match[1]==mode,'invalid benchmark output')
            a,b,c,early,live,hits=map(int,match.groups()[1:])
            need(c==(3 if mode=='direct' else 0) and early+live==4 and
                 hits==early==(4 if mode=='states' else 0),'unaccounted work')
            times[mode]=a,b
        samples.append(times)
    for mode in MODES:
        m=stats(samples,mode)
        print(f'DC_TIME mode={mode} pairs={len(samples)} prep_us={m["prep"]/1000:.2f} '
              f'call_us={m["call"]/1000:.2f} total_us={m["total"]/1000:.2f} '
              f'paired_total_delta_pct={m["total_change"]:.2f}')
