"""Run the production XeFG memory sampler against a deterministic DXGI boundary."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
xefg = root / 'OptiScaler/framegen/xefg'
source = (xefg / 'XeFG_Dx12.cpp').read_text()
assert 'QueryVideoMemoryInfo' in source, 'XeFG must query the active adapter budget'
assert 'DXGI_MEMORY_SEGMENT_GROUP_LOCAL' in source
assert 'GetAdapterLuid()' in source
with tempfile.TemporaryDirectory(prefix='xefg-memory117-') as work:
    path = Path(work)
    harness = path / 'memory.cpp'
    harness.write_text(r'''
#include "XeFGMemoryTelemetry.h"
#include <cassert>
using namespace xefg;
int main() {
    MemoryTelemetry telemetry;
    unsigned polls = 0;
    bool failed = false;
    auto query = [&]() -> std::optional<MemoryUsage> {
        ++polls;
        if (failed) return std::nullopt;
        return MemoryUsage{64, 0};
    };
    for (unsigned n = 0; n < 10000; ++n) {
        const auto generation = n / 100 + 1;
        auto updated = telemetry.Poll({7, generation}, n, query);
        if (n == 0) assert(updated && updated->budget == 64 && updated->usage == 0);
        if (n == 100) assert(!telemetry.Read({7, generation}, n));
    }
    assert(polls == 10);
    assert(!telemetry.Read({8, 100}, 9999));
    assert(!telemetry.Read({7, 100}, 12000));
    failed = true;
    assert(!telemetry.Poll({7, 100}, 10000, query));
    assert(!telemetry.Read({7, 100}, 10000));
    telemetry.Invalidate();
    failed = false;
    assert(!telemetry.Poll({7, 101}, 10001, query));
    assert(telemetry.Poll({7, 101}, 11000, query));
}
''')
    binary = path / 'memory'
    subprocess.run(['g++', '-std=c++20', '-fsanitize=address,undefined',
                    '-fno-pie', '-no-pie', '-I', str(xefg), str(harness), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('XeFG DXGI boundary: 100 generations and 10000 events passed')
