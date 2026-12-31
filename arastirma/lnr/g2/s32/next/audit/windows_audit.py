"""Offline Windows run verifier. Summaries never grant a hardware verdict."""
from __future__ import annotations
import argparse
from array import array
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import stat


HEADER = 'frame,tick,w,h,play,on,applied,inputs,rssKiB,x,y,z,end,ms,cpu,copy,features,compose'
LEGACY = 'frame,tick,play,on,applied,inputs,x,y,z,w,h,ms,cpu,copy,features,compose'
NS = 10**9
UPS = 90  # Neverball 1.6.0
LIMIT_NS = 16_667_000
ROUTES = {'A':1, 'B':2, 'continuous':5, 'cycle':4, 'restart':2}
MAX_END = 5000*NS
MAX_ROWS = 3_000_000
SIZES = ((1920,1080),(2560,1440))


def require(test, reason):
    if not test:
        raise ValueError(reason)


def percentile(ordered, percent):
    i,frac = divmod((len(ordered)-1)*percent,100)
    j = min(i+1,len(ordered)-1)
    return (ordered[i]*(100-frac) + ordered[j]*frac)/100


class Period:
    """One actual presentation per advancing tick, regardless of intermediate steps."""
    def __init__(self):
        self.intervals = array('Q')
        self.elapsed = self.completed = self.steps = self.pending = 0
        self.slack = self.loss = self.over = self.clusters = self.streak = self.longest = 0
        self.gaps = self.longest_gap = self.worst = self.gap_ns = self.repeats = 0
        self.first_gaps = []

    def gap(self, frame, dt):
        self.gaps += 1
        self.gap_ns += dt
        self.longest_gap = max(self.longest_gap,dt)
        if len(self.first_gaps)<16:
            self.first_gaps.append(dict(frame=frame,ms=dt/1e6))

    def stop(self, frame):
        if self.pending>NS:
            self.gap(frame,self.pending)
        self.worst = max(self.worst,self.pending)
        # Never carry surplus steps over a pause, mode change or resolution change.
        self.loss += max(self.slack,0)
        self.pending = self.streak = self.slack = 0

    def add(self, frame, dt, steps):
        self.elapsed += dt
        self.pending += dt
        if not steps:
            self.repeats += 1
            return
        wall,self.pending = self.pending,0
        self.intervals.append(wall)
        self.worst = max(self.worst,wall)
        if wall>LIMIT_NS:
            self.over += 1
            self.clusters += int(not self.streak)
            self.streak += 1
            self.longest = max(self.longest,self.streak)
        else:
            self.streak = 0
        if wall>NS:
            self.gap(frame,wall)
            self.stop(frame)
            return
        self.completed += wall
        self.steps += steps
        # Fixed-point in ns*UPS. Only one quantisation tick may cross a boundary.
        # No backlog can finance a later freeze, or repair an earlier long gap.
        debt = self.slack + wall*UPS - steps*NS
        self.loss += max(0,debt-NS)
        self.slack = max(-NS,min(NS,debt))

    def result(self, frame):
        self.stop(frame)
        ordered = sorted(self.intervals)
        n = len(ordered)
        k = (n+99)//100
        credit = self.completed*UPS-self.loss
        def ms(q):
            return percentile(ordered,q)/1e6 if n else None
        return dict(distinct=n,repeated=self.repeats,elapsed_ns=self.elapsed,
                    credited_s=credit/(NS*UPS),credited_ns_x_ups=credit,
                    complete_s=self.completed/NS,physics_s=self.steps/UPS,
                    fps=n*NS/self.elapsed if self.elapsed else None,
                    p50_ms=ms(50),p95_ms=ms(95),p99_ms=ms(99),worst_ms=self.worst/1e6,
                    over=self.over,clusters=self.clusters,longest_cluster=self.longest,
                    low1=k*NS/sum(ordered[-k:]) if k else None,slow_n=k,
                    gaps=self.gaps,gap_s=self.gap_ns/NS,longest_gap_ms=self.longest_gap/1e6,
                    first_gaps=self.first_gaps)


def summarize(stream, role, width, height, *, legacy=False):
    """Read one recorder stream under independently supplied route and dimensions."""
    require(role in ROUTES and (width,height) in SIZES,'expectation')
    speed = role in ('A','B')
    require(speed or (width,height)==SIZES[1],'long size')
    reader = csv.reader(stream,strict=True)
    fields = (LEGACY if legacy else HEADER).split(',')
    require(next(reader,None)==fields,'columns')
    period = Period()
    warm = 120 if speed else 0
    warm_ms = []
    rss = []
    stages = {k:dict(samples=0,sum_ms=0.,max_ms=None)
              for k in ('cpu','copy','features','compose')}
    n = play = present = bad_size = disabled = missed = enabled = expected = 0
    wrong = toggles = reentries = resizes = off_after = 0
    prev_play = prev_on = prev_input = prev_tick = prev_end = prev_used = 0
    first_eval = first_size = prev_size = first_pos = first_input = None
    elapsed_play = worst = pause = 0
    moved = changed_input = restored = False
    clock_jumps = counter_errors = frame_errors = limited = lead = 0
    first_on = None
    switches = hashlib.sha256()
    for values in reader:
        n += 1
        require(n<=MAX_ROWS and len(values)==len(fields),'truncated or excessive trace')
        r = dict(zip(fields,values))
        frame,tick,w,h,playing,on,used,inputs = (int(r[k]) for k in
            ('frame','tick','w','h','play','on','applied','inputs'))
        pos = tuple(float(r[k]) for k in ('x','y','z'))
        ms = float(r['ms'])
        memory = int(r.get('rssKiB',0))
        require(min(tick,inputs,memory)>=0 and 0<w<=16384 and 0<h<=16384 and
                all(v in (0,1) for v in (playing,on,used)) and all(map(math.isfinite,pos))
                and 0<=ms<=5_000_000,'invalid telemetry')
        duration = round(ms*1e6)
        end = prev_end+duration if legacy else round(float(r['end'])*NS)
        dt = end-prev_end
        require(0<=end<=MAX_END and (dt>0 or n==1 and not dt),'time order')
        if n>1 and abs(dt-duration)>2000:  # 10-digit steady-clock CSV rounding
            clock_jumps += 1
        frame_errors += int(frame!=n)
        counter_errors += int(tick<prev_tick or inputs<prev_input)
        steps = max(tick-prev_tick,0)
        # Detect impossible bursts. At most 250 ms of simulation pipeline skew.
        lead = max(0,lead+steps*NS-dt*UPS)
        limited += int(lead*4>UPS*NS)
        if n==1:
            first_size = (w,h)
        if memory and (not rss or end-rss[-1][0]>=60*NS):
            rss.append((end,memory))
        size = (w,h)
        if prev_size and size!=prev_size:
            resizes += 1
            restored |= size==(width,height)
        bad_size += int(size!=(width,height))
        if on!=prev_on:
            switches.update(f"toggle {n-1} {on}\n".encode())
        toggles += int(on!=prev_on)
        if on and first_on is None:
            first_on = n
        if first_on is not None and not on:
            off_after += 1
        missed += int(used!=int(playing and on))
        if used and first_eval is None:
            first_eval = n
        if n>1:
            worst = max(worst,dt)
        if playing:
            play += 1
            elapsed_play += duration
            expected += on
            enabled += used
            disabled += 1-on
            if not prev_play and play>1:
                reentries += 1
            if play<=warm:
                warm_ms.append(ms)
            else:
                present += 1
                if first_pos is None:
                    first_pos,first_input = pos,inputs
                moved |= first_pos!=pos
                changed_input |= inputs>first_input
                if role!='cycle':
                    wrong += int(on!=int(role!='A'))
        if not (playing and prev_play):
            pause += dt
        for k,stage in stages.items():
            value = float(r[k])
            require(value==-1 or 0<=value<=5_000_000,'stage value')
            if value>=0 and playing and play>warm:
                stage['samples'] += 1
                stage['sum_ms'] += value
                stage['max_ms'] = max(stage['max_ms'] or 0,value)
        active = (playing and prev_play and play>warm and
                  (speed or size==prev_size==(width,height)) and
                  (speed or role=='cycle' or used and prev_used))
        if active:
            period.add(n,dt,steps)
        else:
            period.stop(n)
        prev_play,prev_on,prev_used,prev_end = playing,on,used,end
        prev_tick,prev_input,prev_size = tick,inputs,size
    require(n,'empty')
    def trend(samples):
        if len(samples)<3:
            return None
        return samples[-1][1]-samples[1][1]
    return dict(role=role,width=width,height=height,legacy=legacy,frames=n,play=play,
                presentations=present,tick=prev_tick,inputs=prev_input,wall_ns=prev_end,
                play_reported_s=elapsed_play/NS,pause_s=pause/NS,all_worst_ms=worst/1e6,
                expected=expected,enabled=enabled,disabled=disabled,missed=missed,
                first_eval=first_eval,off_after=off_after,wrong=wrong,
                toggles=toggles,switch_sha=switches.hexdigest(),reentries=reentries,resizes=resizes,restored=restored,
                first_size=list(first_size),final_size=list(prev_size),bad_size=bad_size,
                frame_errors=frame_errors,counter_errors=counter_errors,clock_errors=clock_jumps,
                physics_too_fast=limited,moved=moved,inputs_changed=changed_input,
                rss_ns_KiB=rss,rss_post_first_minute_delta_KiB=trend(rss),
                warmup=len(warm_ms),warm_max_ms=max(warm_ms,default=None),
                first_ms=warm_ms[0] if warm_ms else None,stages=stages,
                **period.result(n))


def decide(info):
    """Arithmetic only. All thresholds use unrounded observations."""
    r = info
    role = r['role']
    speed = role in ('A','B')
    seconds = 120 if speed else 8 if role=='restart' else 1800
    issues,missed = [],[]
    def check(test,key):
        if not test:
            issues.append(key)
    check(not r['legacy'],'legacy')
    check(not r['frame_errors'],'frame')
    check(not r['counter_errors'],'counter')
    check(not r['clock_errors'],'clock')
    check(not r['physics_too_fast'],'physics')
    check(r['moved'] and r['inputs_changed'],'motion')
    check(not r['missed'] and r['enabled']==r['expected'],'applied')
    check(r['credited_ns_x_ups']>=seconds*NS*UPS,'duration')
    check(r['distinct']>=(1000 if speed else 1),'steps')
    if speed:
        check(r['warmup']==120,'warmup')
        check(not r['gaps'],'gap')
    if role=='cycle':
        check(r['enabled'] and r['disabled'] and r['toggles']>=3 and
              r['off_after'] and r['reentries'],'cycle')
        check(r['resizes']>=2 and r['restored'] and
              r['first_size']==r['final_size']==list(SIZES[1]),'restore')
    else:
        check(not r['bad_size'],'resolution')
        if role=='A':
            check(not r['enabled'] and not r['toggles'],'on')
        else:
            check(r['enabled'] and not r['off_after'] and r['toggles']==1 and
                  (not r['wrong'] if speed else r['disabled']<=1),'on')
    if role=='B':
        if r['distinct']*NS<60*r['elapsed_ns'] or not r['elapsed_ns']:
            missed.append('fps')
        if r['p99_ms'] is None or r['p99_ms']>16.667:
            missed.append('p99')
    if role in ('continuous','cycle'):
        check(len(r['rss_ns_KiB'])>=30,'rss')
        if r['gaps']:
            missed.append('stall')
    return dict(readable=True,valid=not issues,targets=not issues and not missed,
                issues=issues,missed=missed,native=False)


def canonical(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_sha(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and
            not getattr(st,'st_file_attributes',0)&1024,'linked evidence')
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def json_file(path):
    file_sha(path)
    require(path.stat().st_size<=4*1024*1024,'metadata size')
    def pairs(items):
        data = dict(items)
        require(len(data)==len(items),'duplicate key')
        return data
    data = json.loads(path.read_bytes(),object_pairs_hook=pairs)
    canonical(data)
    return data


def make_plan(spec, package, settings, campaign, kind='speed', source='synthetic'):
    require(source in ('synthetic','windows-x64') and kind in ('speed','long'),'kind')
    require(re.fullmatch('[A-Za-z0-9_-]{8,48}',campaign),'campaign')
    require(re.fullmatch('[A-Za-z0-9_.-]{1,48}',spec['name']) and
            spec['format'] and spec['width']>0 and spec['params']>0,'model spec')
    for key in ('installation','binary','shader','runtime','graphics','route_script'):
        require(re.fullmatch('[0-9a-f]{64}',settings[key]),key)
    for h in (spec['sha256'],package):
        require(re.fullmatch('[0-9a-f]{64}',h),'identity')
    require(settings['fg'] is False and settings['window'] and settings['driver'] and
            settings['renderer'] and settings['level'] and settings['vsync'] in (0,1) and
            settings['fps_cap']>=0 and re.fullmatch('[0-9a-f]{16}',settings['adapter_luid']),
            'settings')
    jobs = [(role,w,h) for w,h in SIZES for role in 'ABBAAB'] if kind=='speed' else [
        (role,2560,1440) for role in ('continuous','cycle','restart')]
    sessions = [dict(session=f'{campaign}-{i:02}',role=role,width=w,height=h,route=ROUTES[role],
                     level='fence' if role=='restart' else settings['level'])
                for i,(role,w,h) in enumerate(jobs,1)]
    return json.loads(canonical(dict(schema=1,source=source,spec=spec,package=package,
                       settings=settings,campaign=campaign,kind=kind,sessions=sessions)))


def validate_plan(plan):
    require(canonical(plan)==canonical(make_plan(**{k:plan[k] for k in
                    ('spec','package','settings','campaign','kind','source')})),'independent plan')


def request(plan, job):
    validate_plan(plan)
    require(job in plan['sessions'],'job')
    return dict(job,source=plan['source'],plan=digest(plan),settings=plan['settings'],
                model=plan['spec']['sha256'],package=plan['package'],capture=False,
                readback=False,heavy_diagnostics=False,training=False,build=False)


def evidence(folder):
    require(folder.is_dir() and not folder.is_symlink() and
            not getattr(folder.lstat(),'st_file_attributes',0)&1024,'session directory')
    require(not any(p.suffix.lower()=='.rgba' for p in folder.iterdir()),'capture')
    names = ['frames.csv','run.log','run.json']
    if (folder/'monitor.json').exists():
        names.append('monitor.json')
    return {name:file_sha(folder/name) for name in names}


def seal(folder, pid, start_ns, stop_ns, exit_code):
    """Call once on the launcher side, after checking the installed files again."""
    receipt = dict(session=folder.name,pid=pid,start_ns=start_ns,stop_ns=stop_ns,
                   exit_code=exit_code,files=evidence(folder))
    with (folder/'finish.json').open('xb') as out:
        out.write(canonical(receipt))
    return digest(receipt)


def check_log(text, plan, job, info):
    def only(prefix, expected):
        return [s for s in lines if s.startswith(prefix)]==[expected]
    lines = text.splitlines()
    m = plan['spec']
    tag = m['sha256']
    setup = plan['settings']
    issues = []
    if not only('GL ',f"GL {setup['renderer']} vsync {setup['vsync']}"):
        issues.append('renderer')
    if not only('LNR session ',f"LNR session {job['session']} {digest(plan)}"):
        issues.append('session')
    if not only('LNR loaded ',f"LNR loaded {tag} {m['name']} {m['width']} {m['params']}"):
        issues.append('loaded')
    if info['first_eval']:
        if not only('LNR evaluated ',f"LNR evaluated {tag} {info['first_eval']}"):
            issues.append('evaluated')
    elif 'LNR evaluated ' in text:
        issues.append('unexpected evaluation')
    if any(k in text for k in ('G2 error:','LNR error:','LNR front','Reference failure:')):
        issues.append('renderer failure')
    switches = [s for s in lines if s.startswith('toggle ')]
    if len(switches)!=info['toggles'] or hashlib.sha256(
            ''.join(v+'\n' for v in switches).encode()).hexdigest()!=info['switch_sha']:
        issues.append('switches')
    if job['role'] in ('continuous','cycle') and not only('telemetry bytes ','telemetry bytes 393216 row 96'):
        issues.append('unbounded')
    ending = [s for s in lines if s.startswith('frames ')]
    match = re.fullmatch(r'frames (\d+) play (\d+) seconds ([0-9.eE+-]+) tick (\d+) initMs ([0-9.eE+-]+) errors 0',
                         ending[0]) if len(ending)==1 else None
    if (not match or int(match[1])!=info['frames'] or int(match[2])!=info['play'] or
            int(match[4])!=info['tick'] or not 0<=float(match[5])<5e6 or
            not math.isclose(float(match[3]),info['play_reported_s'],rel_tol=1e-5,abs_tol=.01)):
        issues.append('termination')
    return issues,float(match[5]) if match and math.isfinite(float(match[5])) else None


def monitor(data, receipt, plan, job, info):
    """Optional raw counters from an independently reviewed Windows collector."""
    setup = plan['settings']
    name = setup['renderer']
    unsupported = re.search('llvmpipe|lavapipe|softpipe|xvfb|warp|gdi generic|software|swiftshader|synthetic',
                            name,re.I)
    physical = (not unsupported and data.get('physical') is True and data.get('api')=='WGL'
                and data.get('renderer')==name and data.get('driver')==setup['driver']
                and data.get('wgl_luid')==data.get('adapter_luid')==setup['adapter_luid']
                and setup['adapter_luid']!='0'*16 and data.get('pid')==receipt['pid']
                and data.get('session')==job['session'] and data.get('start_ns')==receipt['start_ns'])
    def num(x):
        return type(x) in (int,float) and math.isfinite(x) and x>=0
    movement = all(num(data.get(k)) and data[k]>0 for k in ('camera_changes','direction_changes'))
    clean = all(data.get(k) is False for k in
                ('fg','capture','readback','training','build','other_game','heavy_diagnostics'))
    safety = all(type(data.get(k)) is int and data[k]==0
                 for k in ('gpu_errors','black_frames','freezes','resource_leaks'))
    lifecycle = (job['role']!='cycle' or all(type(data.get(k)) is int and data[k]>0 for k in
                 ('menu','focus_loss','focus_restore','load','reentry')))
    samples = data.get('vram_allocations')
    if samples:
        require(len(samples)<=MAX_ROWS and all(type(t) is int and 0<=t<=info['wall_ns'] and
                    type(b) is int and b>0 for t,b in samples),'VRAM')
        require(all(a[0]<b[0] for a,b in zip(samples,samples[1:])),'VRAM timestamps')
    sufficient = bool(samples and samples[0][0]<=61*NS and samples[-1][0]>=info['wall_ns']-61*NS
                      and all(b[0]-a[0]<=61*NS for a,b in zip(samples,samples[1:])))
    latency = data.get('input_to_display_ms') if data.get('latency_method')=='direct' else None
    def measurement(x):
        return x if num(x) else None
    long = job['role'] in ('continuous','cycle')
    return dict(physical=bool(physical),motion=movement,clean=clean,
                target_adapter=bool(physical and re.search(r'\bRX\s*9070\s*XT\b',name,re.I)),
                safety=safety if long else None,lifecycle=lifecycle if long else None,
                vram_samples=len(samples) if samples else None,vram_covered=sufficient,
                vram_peak_bytes=max(b for _,b in samples) if samples else None,
                vram_post_minute_delta_bytes=(samples[-1][1]-next(b for t,b in samples if t>=60*NS)
                    if samples and samples[-1][0]>=60*NS else None),
                gpu_ms=measurement(data.get('gpu_ms')),queue_ms=measurement(data.get('queue_ms')),
                input_to_display_ms=measurement(latency),
                complete=bool(physical and movement and clean and
                              (not long or safety and lifecycle and sufficient)))


def audit_one(root, plan, job):
    """A readable trace can fail binding, validity or thresholds separately."""
    expected = request(plan,job)
    folder = Path(root)/job['session']
    report = dict(session=job['session'],role=job['role'],readable=False,valid=False,
                  targets=False,native=False,issues=[],missed=[])
    try:
        hashes = evidence(folder)
        with (folder/'frames.csv').open('r',newline='',encoding='ascii') as stream:
            info = summarize(stream,job['role'],job['width'],job['height'])
        report.update(decide(info),summary=info,files=hashes)
        issues = report['issues']
        if canonical(json_file(folder/'run.json'))!=canonical(expected):
            issues.append('manifest')
        receipt = json_file(folder/'finish.json')
        report.update(seal=digest(receipt),pid=receipt['pid'],start_ns=receipt['start_ns'],
                      stop_ns=receipt['stop_ns'])
        require(all(type(receipt[k]) is int and receipt[k]>0 for k in ('pid','start_ns','stop_ns')),
                'process')
        if receipt['files']!=hashes or receipt['session']!=job['session']:
            issues.append('overwritten')
        if receipt['exit_code']!=0:
            issues.append('exit')
        lifetime = receipt['stop_ns']-receipt['start_ns']
        if not info['wall_ns']<=lifetime<=(5100*NS):
            issues.append('lifetime')
        require((folder/'run.log').stat().st_size<4*1024**2,'log size')
        text = (folder/'run.log').read_text('utf8',errors='replace')
        errors,init = check_log(text,plan,job,info)
        issues.extend(errors)
        info.update(init_ms=init,process_ms=lifetime/1e6)
        obs = json_file(folder/'monitor.json') if 'monitor.json' in hashes else {}
        report['observed'] = monitor(obs,receipt,plan,job,info)
        if plan['source']=='windows-x64' and not report['observed']['complete']:
            issues.append('native evidence')
        if hashes!=evidence(folder) or digest(json_file(folder/'finish.json'))!=report['seal']:
            issues.append('changed during audit')
    except (OSError,ValueError,TypeError,IndexError,KeyError,OverflowError,csv.Error) as error:
        report['issues'].append('evidence '+type(error).__name__)
    report['valid'] = report['readable'] and not report['issues']
    report['targets'] = report['valid'] and not report['missed']
    return report


def audit_suite(root, plan, trusted_ledger_sha=None):
    """The caller must supply the digest from independent native review, never the run itself."""
    validate_plan(plan)
    runs = [audit_one(root,plan,job) for job in plan['sessions']]
    issues = []
    if len({r.get('pid') for r in runs})!=len(runs):
        issues.append('repeated process')
    if any(a.get('stop_ns',1)>b.get('start_ns',0) for a,b in zip(runs,runs[1:])):
        issues.append('order or overlap')
    if len({r.get('files',{}).get('frames.csv') for r in runs})!=len(runs):
        issues.append('reused trace')
    ledger = digest(dict(plan=digest(plan),seals=[r.get('seal') for r in runs]))
    if trusted_ledger_sha is not None and ledger!=trusted_ledger_sha:
        issues.append('external seal mismatch')
    reviewed = plan['source']=='windows-x64' and ledger==trusted_ledger_sha
    for r in runs:
        r['native'] = reviewed and not issues and r['targets'] and r['observed']['complete']
    pairs = []
    if plan['kind']=='speed':
        for i in range(0,len(runs),2):
            off,on = sorted(runs[i:i+2],key=lambda r:r['role'])
            pair = dict(A=off['session'],B=on['session'])
            if off['valid'] and on['valid']:
                a,b = off['summary'],on['summary']
                pair['B_minus_A'] = {k:b[k]-a[k] for k in
                    ('fps','low1','p50_ms','p95_ms','p99_ms','worst_ms','over','clusters','init_ms')}
                pair['B_minus_A']['mean_ms'] = 1000/b['fps']-1000/a['fps']
            pairs.append(pair)
    valid = not issues and all(r['valid'] for r in runs)
    native = valid and all(r['native'] for r in runs)
    return dict(model=plan['spec']['sha256'],package=plan['package'],kind=plan['kind'],
                source=plan['source'],plan=digest(plan),ledger=ledger,issues=issues,
                readable=all(r['readable'] for r in runs),valid=valid,
                targets=valid and all(r['targets'] for r in runs),reviewed=reviewed,native=native,
                target_adapter=native and all(r['observed']['target_adapter'] for r in runs),
                runs=runs,pairs=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan',type=Path)
    parser.add_argument('root',type=Path)
    parser.add_argument('--reviewed-ledger')
    args = parser.parse_args()
    report = audit_suite(args.root,json_file(args.plan),args.reviewed_ledger)
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report['native'] else 3 if report['targets'] else 2


if __name__=='__main__':
    raise SystemExit(main())
