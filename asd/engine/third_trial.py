"""Held-out evaluation of the frozen seed_trial schedules on UE metadata.

Only integer ordinals go to the C++ simulator. Frame rates, costs, lead times
and machine load are assumptions. A zero-frame bind is not a post-zero hit.
The four revisions are one project, not four independent games.
"""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import seed_trial as st

REVISIONS = ('atelier_first','atelier_old','atelier_mid','atelier_new')


def scenarios():
    for source,target in combinations(REVISIONS,2):
        label = 'primary' if (source,target)==('atelier_old','atelier_new') else 'forward'
        yield label,source,target
    yield 'reverse','atelier_new','atelier_old'
    for source in REVISIONS:
        yield 'same_record',source,source
        for target in ('sun_new','practice_new'):
            yield 'other_project',source,target


def runner(exe):
    def replay(inputs):
        data = ''.join(' '.join(map(str,row))+'\n' for row in inputs)
        output = subprocess.run([exe,'replay'],input=data,text=True,capture_output=True,
                                timeout=60,check=True).stdout.splitlines()
        return [tuple(map(int,line.split())) for line in output]
    return replay


def score(rows,replay):
    inputs = [row for row,_ in rows]
    results = replay(inputs)
    if len(inputs)!=96 or len(results)!=len(inputs):
        raise ValueError('incomplete parameter sweep')
    scores = {}
    for (row,(early,opening,graphics,later)),actual in zip(rows,results):
        if actual != st.reference(row):
            raise ValueError('C++ and reference disagree')
        n,lead,fps,cost,busy = row[:5]
        started,used,late = actual
        if (not 0<=started<1<<n or used&~started or late&~started or late&used or
                used&~(early|opening|later) or busy==90 and started):
            raise ValueError('invalid result masks')
        size = int.bit_count
        post = used & (early|later)
        scores[lead,fps,cost,busy] = dict(started=size(started),zero=size(used&opening),
            early=size(used&early),post0=size(post),graphics=size(post&graphics),
            late=size(late),unused=size(started & ~(used|late)))
    if len(scores)!=96:
        raise ValueError('duplicate scenario')
    # Fixed example from MOTOR-IKI-KAYIT. The full sweep counts separately.
    sample = {busy:scores[500,30,8,busy] for busy in (30,60,75,90)}
    early,_,graphics,later = rows[0][1]
    report = dict(slots=inputs[0][0],horizon=inputs[0][6],
                  graphics_slots=graphics.bit_count(),
                  post0_matches=(early|later).bit_count(),
                  graphics_matches=((early|later)&graphics).bit_count(),sample=sample)
    horizon = inputs[0][6]
    report['post0_ordinals'] = dict(Counter(t for t in inputs[0][7:] if 0<t<=horizon))
    # Vary pre-existing lead only, keeping the fixed example at 30% load.
    for metric in ('post0','graphics'):
        report['lead_'+metric] = {lead:scores[lead,30,8,30][metric]
                                 for lead in (0,250,500,1000)}
    return report,scores


def direction(source,target,replay):
    st.rr.check(source)
    st.rr.check(target)
    early = st.rr.plan(source,'early')
    times = st.rr.plan(source,'later')[:32]
    mixed = st.mixed(source,32)
    skip = 'empty' if not early else 'over_32' if len(early)>32 else None
    post = [r for r in target if 0<r.first<=300]
    report = dict(source_early=len(early),early_skip=skip,target_post0=len(post),
                  target_zero=sum(r.first==0 for r in target),
                  target_early=sum(r.first<=60 for r in post),
                  target_graphics=sum(r.kind=='graphics' for r in post),
                  identical_order=times==mixed,plans={})
    if not times:
        report.update(time_mixed_skip='no_source_after_zero',cases=0,
                      post0_delta=None,graphics_delta=None)
        return report
    scores = {}
    for mode in (('time','mixed') if skip else ('early','time','mixed')):
        # Reuse the previous experiment verbatim, including its 32-slot cap,
        # deadlines, tie-breaks, exact row identity and full 96-condition grid.
        rows = list(st.cases(source,target,mode))
        report['plans'][mode],scores[mode] = score(rows,replay)
    report['cases'] = sum(map(len,scores.values()))
    for metric in ('post0','graphics'):
        diff = Counter(win=0,tie=0,loss=0)
        for key,t in scores['time'].items():
            delta = scores['mixed'][key][metric]-t[metric]
            diff['win' if delta>0 else 'loss' if delta<0 else 'tie'] += 1
        report[metric+'_delta'] = dict(diff) if report['target_'+metric] else None
    return report


def trial(exe,root):
    import third_ue
    data = third_ue.load(root)
    replay = runner(exe)
    cases = pairs = 0
    for tag,a,b in scenarios():
        result = direction(data[a],data[b],replay)
        print('THIRD',tag,a,b,json.dumps(result,sort_keys=True,separators=(',',':')))
        cases += result['cases']
        pairs += 1
    print(f'THIRD PASS pairs={pairs} cases={cases} load=synthetic ms=assumed game=0 driver_calls=0')
    return data


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('Expected test_seed_window executable and third_ue input root')
    trial(Path(sys.argv[1]).resolve(),sys.argv[2])
