"""FG-01. Compare the high-multiplier guard to an independent event queue.

Linux CPU fixture only. Each trial has a fresh process, a simulated DX12
driver and a 16 ms frame interval. No physical latency measurement.
"""
from collections import Counter, deque
import hashlib
import os
from pathlib import Path
import platform
import random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT/'tests/lemmylevni2/openfg_latency221.py'
DRIVER = ROOT/'OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp'
PACER = ROOT/'OptiScaler/framegen/openfg/OpenFG_Pacer.cpp'
SEED = 223119


def source():
    scope = {'__file__': str(FIXTURE)}
    setup, sep, _ = FIXTURE.read_text().partition('with tempfile.TemporaryDirectory() as ')
    if not sep:
        raise ValueError('missing fixture')
    exec(compile(setup, str(FIXTURE), 'exec'), scope)
    text = scope['cpp'].split('namespace MenuCommon')[0]
    old = 'Clock::time+=std::chrono::milliseconds(lag);return answer;'
    if text.count(old) != 1:
        raise ValueError('unexpected simulated SDK')
    return text.replace(old, 'if (enable && !answer) Clock::time+=std::chrono::microseconds(lag);return answer;') + r'''
int main(){
    using namespace OpenFG;
    AntiLag2 al;
    long long at;
    int x,request,opt,open;
    while(scanf("%lld%d%d%d%d%d%d",&at,&x,&lag,&request,&opt,&answer,&open)==7){
        Clock::time=Clock::time_point(std::chrono::microseconds(at));
        s_gameFrames=ReflexHooks::n=x-1;
        State::Instance().openFgActive=open;
        Config::Instance()->OpenFGAntiLagAt4X.on=opt;
        al.requested=request;
        if(open) NoteOwnPresent(Clock::now());
        state=-1;
        assert(al.al2_sleep()==answer && limit==60);
        assert(Config::Instance()->OpenFGAntiLagAt4X.on==opt && al.requested==request);
        printf("%d %d\n",observed,state);
    }
}
'''


def predict(sequence):
    # This oracle keeps all unexpired medium events. It has no ring index.
    disabled = False
    heavy = high = None
    medium = deque()
    for t, x, lag, request, opt, answer, opened in sequence:
        if opened and x >= 4:
            high = t
        guard = opened and (x >= 4 or (high is not None and t-high < 3_000_000))
        enabled = request and (not guard or (opt and not disabled))
        if not opened:
            status = -1
        elif answer:
            status = 5
        elif not request:
            status = 4
        elif not guard:
            status = 3
        elif disabled:
            status = 2
        else:
            status = opt
        if enabled and guard and not answer:
            if lag > 40_000:
                if heavy is not None and t-heavy < 10_000_000:
                    disabled = True
                heavy = t
            elif lag > 24_000:
                while medium and medium[0] <= t-10_000_000:
                    medium.popleft()
                medium.append(t)
                if len(medium) >= 5:
                    disabled = True
            if disabled:
                status = 2
        yield int(enabled), status


def replay(exe):
    rng = random.Random(SEED)
    counts = Counter()
    stream = hashlib.sha256()
    for trial in range(160):
        t = 1_000_000
        rows = []
        for _ in range(240):
            x = rng.choice([2, 3, 4, 5, 6])
            lag = rng.choice([0, 23999, 24000, 24001, 25000, 30500, 39999, 40000, 40001, 70000])
            rows.append((t, x, lag, int(rng.random()<.85), int(rng.random()<.85),
                         0 if rng.random()<.94 else -1, int(rng.random()<.85)))
            t += rng.choice([75000, 125000, 300000, 1500000, 2500000, 2999999, 3000000, 3000001])
        text = ''.join(' '.join(map(str, row))+'\n' for row in rows)
        out = subprocess.check_output([exe], input=text, text=True, cwd=exe.parent, timeout=10)
        stream.update((text+out).encode())
        actual = [tuple(map(int, line.split())) for line in out.splitlines()]
        for i, (got, want) in enumerate(zip(actual, predict(rows), strict=True)):
            if got != want:
                raise ValueError(f'{trial=} event={i} input={rows[i]} {got=} {want=}')
            counts[got[1]] += 1
    if counts.total() != 38_400 or set(counts) != set(range(-1, 6)):
        raise ValueError(f'incomplete coverage {counts}')
    print('stream', stream.hexdigest())
    print('PASS', 'seed', SEED, 'sessions', 160, 'calls', counts.total(), 'statuses', sorted(counts.items()))


def main():
    cxx = os.environ.get('CXX', 'g++')
    flags = ['-std=c++20', '-O1', '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
    print(platform.system(), platform.machine(), platform.python_version(),
          subprocess.check_output([cxx, '--version'], text=True).splitlines()[0], *flags, flush=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        src, exe = work/'probe.cpp', work/'fg'
        src.write_text(source(), encoding='utf-8')
        subprocess.run([cxx, *flags, '-I', ROOT, src.name, '-o', exe.name], cwd=work, check=True)
        for file in (Path(__file__), FIXTURE, DRIVER, PACER, src, exe):
            print(file.name, hashlib.sha256(file.read_bytes()).hexdigest(), flush=True)
        replay(exe)


if __name__ == '__main__':
    main()
