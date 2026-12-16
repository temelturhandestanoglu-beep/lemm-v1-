"""Round-trip the candidate's actual C++ logger fields with a synthetic clock and stdout sink."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

from review import summarize, compare

SOURCE = r"""
#include <cstdio>
#include <string>
#include <stdexcept>
#include <misc/HitchMeter.h>
static unsigned GetCurrentThreadId() { return 31; }
template<class... Args> void publish(std::string line, Args... values) {
    ((line.replace(line.find("{}"), 2, std::to_string(values))), ...);
    if (line.find("{}") != std::string::npos) throw std::runtime_error("missing value");
    std::puts(line.c_str());
}
#define LOG_INFO(...) publish(__VA_ARGS__)
#define LEMMY_HITCH_BASE_FPS 30
static uint64_t nowUs = 1;
#define Now() nowUs
#include <misc/HitchTrace.h>
#undef Now
int main(int argc, char**) {
    const unsigned period = argc == 1 ? 10 : 20;
    int chain = 1;
    using namespace LemmyHitch;
    Observe(&chain);
    Observe(&chain, true);
    for (unsigned i = 0; i < 1000; ++i) {
        // Equal 400 ms groups. 60 ms, 60 ms, then eight 35 ms intervals,
        // or ten 40 ms intervals. Two output calls per base interval.
        const bool group = i % period < 10;
        const bool hitch = group && i % 10 < 2;
        const uint64_t duration = group ? (hitch ? 60000 : 35000) : 40000;
        Base().Spend(Kind::Nr, 17);
        if (hitch) Base().Spend(Kind::Pso, 777);
        Base().Status(2, 0, true);
        nowUs += duration / 2;
        Observe(&chain, true);
        nowUs += duration / 2;
        Observe(&chain, true);
        Observe(&chain);
    }
}
"""


def main(root):
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'pair'
        (Path(tmp)/'Logger.h').write_text('// stdout test sink\n', encoding='ascii')
        subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-x', 'c++', '-',
                        '-I', tmp, '-I', str(root / 'OptiScaler'), '-o', str(exe)], input=SOURCE,
                       text=True, check=True)
        data = []
        for args, count in (([], 100), (['b'], 50)):
            lines = subprocess.check_output([str(exe)] + args, text=True).splitlines()
            item = summarize(lines)
            a, = item['base']
            out, = item['output']
            assert a['n'] == 1000 and out['n'] == 2000
            assert a['events'] == count and a['slow'] == count * 2
            assert a['slowLemmyPSOus'] == count * 2 * 777 and a['psoCalls'] == count * 2
            assert a['slowNRus'] == count * 2 * 17 and a['nrCalls'] == 1000
            assert a['us'] == out['us'] == 40000000
            assert a['sdkSamples'] == 1000 and a['queued'] == 2000 and a['sdkNonNominal'] == 0
            assert a['highestWindowP99us'] == 60000 and out['maxus'] == 30000
            data.append(item)
        diff = compare(*data)
        assert diff == {'eventRateChangePct': -50, 'excessRateChangePct': -50}
        print('PASS synthetic logger round-trip: 2000 base, 4000 output, 2 fixed timelines, no game')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
