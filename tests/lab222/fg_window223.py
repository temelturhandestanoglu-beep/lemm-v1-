"""OpenFG-01. Run from the tree under test. No GPU, actual SDK or wall-clock delays."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
DRIVER = Path('OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp')
BASE = 'tests/lemmylevni2/openfg_latency221.py'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def windows(dst):
    # Reuse the original CPU fixture, extracting the actual production al2_sleep.
    path = ROOT / BASE
    scope = {'__file__': str(path)}
    setup, sep, _ = path.read_text().partition('with tempfile.TemporaryDirectory() as ')
    assert sep
    exec(compile(setup, str(path), 'exec'), scope)
    body = scope['cpp'].split('namespace MenuCommon')[0]
    # Only change the time unit and the clock behavior of the simulated SDK.
    old = 'Clock::time+=std::chrono::milliseconds(lag);return answer;'
    assert body.count(old) == 1
    body = body.replace(old, 'if (enable && !answer) Clock::time+=std::chrono::microseconds(lag);return answer;')
    body += r"""
int main(){
    using namespace OpenFG;
    AntiLag2 driver;
    long long at;
    int mult, request, opt, open;
    while (scanf("%lld%d%d%d%d%d%d", &at, &mult, &lag, &request, &opt, &answer, &open)==7) {
        auto t=Clock::time_point(std::chrono::microseconds(at));
        Clock::time=t;
        s_gameFrames=ReflexHooks::n=mult-1;
        driver.requested=request;
        State::Instance().openFgActive=open;
        Config::Instance()->OpenFGAntiLagAt4X.on=opt;
        if(open) NoteOwnPresent(t);
        state=-1;
        int result=driver.al2_sleep();
        assert(result==answer && limit==60 && driver.requested==request);
        assert(Config::Instance()->OpenFGAntiLagAt4X.on==opt);
        assert((Clock::now()-t).count()==(observed && !answer ? lag : 0));
        printf("%d %d\n", observed, state);
    }
}
"""
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'window'
        subprocess.run(['g++', '-std=c++20', '-I', ROOT, '-O1', '-no-pie', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', exe], input=body, text=True, check=True)

        def session(name, sequence):
            # Each row contains virtual start us, delay us, expected SDK enable, status
            # and optional overrides (requested, opt-in, SDK return, OpenFG active).
            inputs = []
            for t, delay, enabled, state, *extra in sequence:
                request, opt, answer, opened = extra or (1, 1, 0, 1)
                inputs.append((t, x, delay, request, opt, answer, opened))
            assert all(b[0] >= a[0] + a[2] for a, b in zip(inputs, inputs[1:]))
            lines = ''.join(' '.join(map(str, i)) + '\n' for i in inputs)
            out = subprocess.check_output([exe], input=lines, text=True).splitlines()
            for i, (args, expected, line) in enumerate(zip(inputs, sequence, out, strict=True), 1):
                actual = tuple(map(int, line.split()))
                want = tuple(expected[2:4])
                rows.append((name, i, *args, *actual, *want, 'PASS' if actual == want else 'FAIL'))

        for x in (4, 5, 6):
            four = [(t, 25000, 1, 1) for t in (100000, 200000, 300000, 400000)]
            for delay in (23999, 24000, 24001, 40000, 40001):
                # A single heavy hold belongs to its own counter.
                fired = delay in (24001, 40000)
                session('duration_' + str(delay), four + [(500000, delay, 1, 2 if fired else 1),
                        (600000, 0, int(not fired), 2 if fired else 1)])
            for offset in (-1, 0, 1):
                last = 10100000 + offset
                # Exactly 10 s removes event 1. Event 6 still falls within 10 s of event 2.
                session('window_' + str(offset), four + [(last, 25000, 1, 2 if offset < 0 else 1),
                        (last+50000, 25000, int(offset >= 0), 2), (last+100000, 0, 0, 2)])
            session('epoch_zero', [(0, 25000, 1, 1), *four[:3], (400000, 25000, 1, 2), (500000, 0, 0, 2)])
            session('skip_and_resume', four + [
                (500000, 25000, 0, 0, 1, 0, 0, 1),  # opt-out
                (600000, 25000, 0, 4, 0, 1, 0, 1),  # disabled request
                (700000, 25000, 1, 5, 1, 1, -1, 1), # SDK refusal
                (800000, 25000, 1, -1, 1, 1, 0, 0), # not OpenFG
                (900000, 25000, 1, 2), (1000000, 0, 0, 2),
                (1100000, 0, 0, 4, 0, 1, 0, 1), (1200000, 0, 0, 2)])
            session('new_process', [(100000, 25000, 1, 1), (150000, 0, 1, 1)])
            # Wrap the five-slot ring many times without any five holds in 10 s.
            session('rolling', [(100000+2500000*i, 25000, 1, 1) for i in range(32)] +
                    [(77700000, 25000, 1, 2), (77800000, 0, 0, 2)])
    with dst.open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('case event virtual_start_us x delay_us request opt_in sdk_answer open sdk_enable status expected_enable expected_status result'.split())
        w.writerows(rows)
    return int(any(r[-1] != 'PASS' for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    dst = parser.parse_args().out
    dst.mkdir(parents=True, exist_ok=False)
    manifest = {'run': 'CPU, virtual clock, simulated driver', 'machine': platform.machine(),
                'python': platform.python_version(), 'compiler': subprocess.check_output(
                    ['g++', '--version'], text=True).splitlines()[0], 'driver_sha256': digest(DRIVER),
                'fixture_sha256': digest(BASE), 'tests': {}}
    # Capture executable identities before the audit probes clean their temporary directories.
    binaries = {}

    def identity(event, args):
        if event == 'subprocess.Popen' and Path(args[0]).name in ('probe', 'window'):
            binaries[digest(args[0])] = None

    sys.addaudithook(identity)
    for name, count, executables in [('fg_probe222', 340, 3), ('fg_holds222', 105, 1), ('fg_window223', 315, 1)]:
        binaries.clear()
        file = dst / (name + '.csv')
        test = HERE / (name + '.py')
        if name == 'fg_window223':
            rc = windows(file)
        else:
            sys.argv = [str(test), '--out', str(file)]
            try:
                runpy.run_path(str(test), run_name='__main__')
            except SystemExit as exc:
                rc = exc.code
            else:
                raise RuntimeError('missing audit exit code')
        # Keep repository line endings and stable digests on disk.
        file.write_bytes(file.read_bytes().replace(b'\r\n', b'\n'))
        with file.open(newline='') as f:
            rows = list(csv.DictReader(f))
        failures = sum(r['result'] != 'PASS' for r in rows)
        if len(rows) != count or len(binaries) != executables or rc != int(bool(failures)):
            raise RuntimeError(f'{name}: {len(rows)} rows, {len(binaries)} binaries, {rc=}, {failures=}')
        manifest['tests'][name] = {'test_sha256': digest(test), 'binary_sha256': list(binaries),
                                    'csv_sha256': digest(file), 'rows': count, 'failures': failures, 'exit': rc}
        print(name, count, 'failures', failures)
    (dst / 'fg.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return max(test['exit'] for test in manifest['tests'].values())


if __name__ == '__main__':
    raise SystemExit(main())
