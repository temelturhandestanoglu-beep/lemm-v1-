"""Exercise the production OpenSR version gate with a modeled PE boundary."""
from pathlib import Path
import subprocess
import tempfile
from test_daniel_pending_retirement import function

source = (Path(__file__).resolve().parents[1] /
          'OptiScaler/upscalers/opensr/OpenSrFeature_Dx12.cpp').read_text()
usable = function(source, 'bool Usable(LUID adapter)')
assert 'SupportedModelVersion(path)' in usable, 'OpenSR must enforce the 310.5.3 minimum before runtime Check'
assert usable.index('SupportedModelVersion(path)') < usable.index('s_api.Check(&adapter, path)')
body = function(source, 'bool SupportedModelVersion(')
fixture = r'''
#include <cassert>
#include <string>
#include <tuple>
struct version_t { unsigned major, minor, patch, reserved; };
namespace Util {
version_t metadata{};
bool readable = true;
bool GetFileVersion(const std::wstring&, version_t* file, version_t*) {
    *file = metadata;
    return readable;
}
}
''' + body + r'''
int main() {
    Util::metadata = {310, 5, 2, 100};
    assert(!SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::metadata = {310, 5, 3, 0};
    assert(SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::metadata = {310, 6, 0, 0};
    assert(SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::metadata = {311, 0, 0, 0};
    assert(SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::readable = false;
    assert(!SupportedModelVersion(L"nvngx_dlss.dll"));
}
'''
with tempfile.TemporaryDirectory(prefix='opensr-model117-') as temp:
    path = Path(temp)
    probe, binary = path / 'probe.cpp', path / 'probe'
    probe.write_text(fixture)
    subprocess.run(['g++', '-std=c++20', '-fsanitize=address,undefined', '-fno-pie',
                    '-no-pie', str(probe), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('OpenSR model version gate: 5 cases passed under ASan/UBSan')
