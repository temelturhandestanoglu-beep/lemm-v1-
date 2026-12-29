"""From the real ACO exception to network admission and device loss, without a GPU or a real timer."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

here = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument('--root', type=Path, default=here.parents[1], help='production sources, e.g. the previous checkout')
root = ap.parse_args().root
suite = runpy.run_path(str(here / 'run.py'))
runtime = (root / suite['MOCHI']).read_text(encoding='utf-8-sig')
core = root / 'third_party/mochizuki/windows/src/core'
graph = (core / 'nr_graph.cpp').read_text(encoding='utf-8-sig')
binary = (core / 'nr_pipeline_binary.hpp').read_text(encoding='utf-8-sig')
nrvk = (core / 'nrvk.hpp').read_text(encoding='utf-8-sig')


def cut(src, start, end):
    part = suite['cut'](src, start, end)
    if not part:
        raise ValueError(f'missing production code between {start!r} and {end!r}')
    return part


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError('missing or ambiguous fixture anchor: ' + old[:80])
    return src.replace(old, new)


def struct(name):
    start = runtime.index('struct ' + name + '\n{')
    return runtime[start:runtime.index('\n};', start) + 3]


# Reuse the queue, allocator and clock from network_switch. Replace its simplified types
# with the actual keys, geometry and errors. The original suite runs independently.
template = 'network_switch.cpp.in'
fixture = (here / template).read_text().split('int main() {')[0]
fixture = replace(fixture, cut(fixture, 'struct NetworkKey {', 'struct ID3D12Resource'),
                  struct('NetworkKey') + '\n' + struct('Geometry') + '\n')
fixture = replace(fixture, cut(fixture, 'struct NrError {', 'static ULONGLONG tick'), '')
fixture = replace(fixture, 'int model_width() { return 3840; }', 'UINT model_width() { return 2560; }')
fixture = replace(fixture, 'int model_height() { return 2160; }', 'UINT model_height() { return 1440; }')
fixture = replace(fixture, 'void unlock()', 'bool try_lock() { return gate.try_lock(); }\n        void unlock()')
fixture = replace(fixture, 'NrError::Kind buildErrorKind = NrError::OutOfMemory;',
                  'NrError::Kind buildErrorKind = NrError::Other;')
fixture = replace(fixture, 'const char* buildError = "injected builder failure";', 'char buildError[320] {};')
fixture = replace(fixture, 'UINT64 usage = 11498', 'unsigned reads = 0;\n        UINT64 usage = 11498')
fixture = replace(fixture, 'u=usage*MB;', '++reads; u=usage*MB;')
fixture = replace(fixture, 'vram = {10049, 15419}', 'vram = {0, 10049, 15419}')
fixture = replace(fixture, 'started=true; assert(keep == (vk.buildQueue != vk.queue));',
                  'started=true; building=true; ++starts; assert(keep == (Serves(buildKey) && vk.buildQueue != vk.queue));')
fixture = replace(fixture, '    @FAILED@', '''    unsigned starts = 0;
    Hold<NetworkKey> gridRetry;
    bool gridBuild = false, gridStale = false, gridWait = false, gridVoted = false, gridReady = false, result = true;
    std::atomic<bool> failed {}, deviceLost {}, released {};
    FakeFence fence;
    struct { FakeFence* fence; } fromVk { &fence };
    @LOSE@
    @BUILD@
    @FRAME@
    @FAILED@''')
for marker, (path, start, end) in suite['EXTRACTS'][template].items():
    if path != suite['MOCHI']:
        raise ValueError(path)
    fixture = replace(fixture, marker, cut(runtime, start, end))

# Inject the Vulkan result at the import call, not at buildErrorKind. Keep Build's
# catch block and publication of the kind and text, and the old one-shot test hook.
build = cut(runtime, '    void Build(', '        buildEnded.notify_all();')
inject = cut(build, 'if (hooks.buildOomOnce', '// The pipelines an earlier build')
catch = cut(build, '        catch (const std::exception& e)\n        {\n            kind = KindOf(e);',
            '        if (error[0] && abandon)')
publish = cut(build, 'std::memcpy(buildError, error, sizeof error);', '        buildSeconds =')


def fallback(binary, runtime):
    """A13. Import and driver are CPU stubs. Keep the full-bundle and Build dispatchers intact."""
    def part(start, end):
        pos = binary.index(start)
        return binary[pos:binary.index(end, pos)]

    dispatcher = "".join((
        part("struct Mode {", "// The bundle's own ACO") + part("inline void configure(", "inline std::string alias_of"),
        part("inline std::string directory()", "inline std::vector<std::string> shell_dirs()"),
        part("inline bool network_path(", "// Diagnostic control"),
        part("inline thread_local bool driver_only", "inline VkResult create_aco("),
        part("inline VkResult create_or_default(", "} // namespace nr::binary"),
    ))
    start = runtime.index("const nr::BuildCancelScope cancel(&abandon);")
    end = runtime.index("\n            }\n            pipelines.Finish();", start)
    retry = runtime[runtime.index("try", start):end]
    return dispatcher, retry


dispatch, retry = fallback(binary, runtime)
cpp = (here / 'aco_recovery222.inc').read_text()
for marker, chunk in {
    '@FIXTURE@': fixture,
    '@I4BASE@': cut(graph, 'static std::string i4base(', '#define NR_KBASE'),
    '@TCHAIN@': cut(graph, 'static bool tchain_kern(const std::string& k00) {', '#ifndef NR_PERSIST_DF'),
    '@ALIAS@': cut(binary, 'const auto alias = [&]() -> std::string {', 'if (findTemplate(name) ||'),
    '@FALLBACK@': retry,
    '@DISPATCH@': dispatch,
    '@BINARY@': cut(binary, 'struct Error : std::runtime_error', 'struct Features {'),
    '@NRVK@': cut(nrvk, 'struct HostMemoryError :', '#define NRVK_CHECK'),
    '@ERROR@': cut(runtime, 'struct NrError :', 'void Check(HRESULT hr,'),
    '@LOSE@': cut(runtime, '    void Lose(const char* why)', '    // After the release, fromVk'),
    '@BUILD@': '''    void Complete(VkResult result, bool hook = false)
    {
        assert(building && !buildDone);
        const auto& config = buildKey;
        char error[sizeof buildError] {};
        NrError::Kind kind = NrError::Other;
        struct { bool buildOomOnce; } hooks { hook };
        try
        {
''' + inject + '''            nr::binary::check(result, "import binary");
            built = std::make_unique<ProductRuntime>();
        }
''' + catch + publish + '''        buildDone = true;
    }
''',
    '@FRAME@': cut(runtime, '    bool EnsureFrameNetwork(', '    // The build for buildKey, on the builder thread'),
    '@GUARD@': cut(runtime, 'int32_t Failed(Session* s,', 'int32_t QueryCapabilities('),
}.items():
    cpp = replace(cpp, marker, chunk)

with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'aco_recovery222'
    flags = ['-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-pthread', '-DNR_INT4=1',
             '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
    if os.environ.get('LEMMYLEVNI_VULKAN_HEADERS'):
        flags += ['-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS']]
    subprocess.run([os.environ.get('CXX', 'g++'), *flags, '-x', 'c++', '-', '-o', str(exe)],
                   input=cpp, text=True, check=True)
    raise SystemExit(subprocess.run([str(exe)], timeout=60).returncode)
