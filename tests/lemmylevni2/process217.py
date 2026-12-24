"""The process's start and exit, and the names of the settings. Pass --base <commit> --expect-red to see each fault in it.

1. The GPU probe on the startup thread undoes the device references amdxc64 leaks. D3D12 gives one device per adapter: a device
   the game, or the D3D11 bridge, made meanwhile on another thread lost its reference and was freed in use (OpenNR 0.8.1).
2. Static destructors run at the process's exit, when the driver can no longer release a resource: nothing they reach may own one.
3. Every setting is read back under the name, and into the field, it is saved from.
4. A flag that a thread raises around a nested call of its own does not count for the game's other threads, and does not stay up
   when two of them overlap; State needs no storage of the thread's own once it is made (OpenNR 0.8.1).
5. Two tables that two threads can reach at once, the FFX contexts and the D3D11 device's hooks, are locked."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--base')
parser.add_argument('--expect-red', action='store_true')
args = parser.parse_args()


def text(path):
    if args.base:
        data = subprocess.check_output(['git', 'show', f'{args.base}:OptiScaler/{path}'], cwd=ROOT)
    else:
        data = (ROOT / 'OptiScaler' / path).read_bytes()
    return data.decode('utf-8-sig').replace('\r\n', '\n')


def cut(source, start, end, after=0):
    i = source.index(start, after)
    return source[i:source.index(end, i) + len(end)]


failed = []


def expect(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (' ' + detail if detail else ''))
    if not ok:
        failed.append(name)


# 1 ----------------------------------------------------------------------------------------------------------------------
gpu, header = text('misc/IdentifyGpu.cpp'), text('misc/IdentifyGpu.h')
body = gpu[gpu.index('void IdentifyGpu::updateD3d12Capabilities('):]
entry = cut(body, '    if (hasD3d12Capabilities)', ';\n')
lock = body[body.index('    {\n        std::', body.index('D3d12Proxy::Init(')):body.index('    struct D3d12Result')]
end = body.index('while (', body.index('auto post = localDevice->Release();'))
undo = body[body.rindex('amdExtD3DFactory->Release();', 0, end):body.index('\n                            }\n', end) + 31]
undo = undo[undo.index('}') + 1:]
wait = cut(gpu, 'void IdentifyGpu::waitD3d12Probe()', '\n}\n') if 'waitD3d12Probe' in gpu else ''
fields = cut(header, '    inline static ' + ('std::atomic<bool> hasD3d12Capabilities' if wait else 'bool hasD3d12Capabilities'),
             'mutex mutex {};\n')
program = r'''
#include <atomic>
#include <chrono>
#include <cstdio>
#include <functional>
#include <mutex>
#include <thread>
using DWORD = unsigned; using ULONGLONG = unsigned long long; using ULONG = unsigned;
static std::atomic<int> speed { 1 };
static ULONGLONG ticks() { return ULONGLONG(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()); }
static ULONGLONG GetTickCount64() { static const ULONGLONG first = ticks(); return 1000 + (ticks() - first) * speed; }
static DWORD GetCurrentThreadId() { static std::atomic<DWORD> next { 1 }; thread_local DWORD id = next++; return id; }
static void Sleep(DWORD ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
#define LOG_WARN(...) (void) 0
struct Device { std::atomic<long> refs { 0 }; std::atomic<bool> game { false }, freed { false };   // freed: while the game holds it
  ULONG AddRef() { return ULONG(++refs); } ULONG Release() { const long n = --refs; if (n <= 0 && game) freed = true; return ULONG(n); } };
static Device adapterDevice;                       // D3D12's one device of the adapter
struct IdentifyGpu {
''' + fields + ('    static void waitD3d12Probe();\n' if wait else '') + r'''
    static void updateD3d12Capabilities(int busyMs);
};
''' + wait + r'''
void IdentifyGpu::updateD3d12Capabilities(int busyMs)
{
''' + entry + lock + r'''
    auto* localDevice = &adapterDevice;
    localDevice->AddRef();                        // the probe's own device
    localDevice->AddRef();
    auto pre = localDevice->Release();
    localDevice->AddRef();                        // amdxc64 keeps one reference
    Sleep(busyMs);
''' + undo + r'''
    localDevice->Release();
}
int main(int, char** argv)
{
    // busy: how long the probe takes; at: when the game makes its device; fast: ticks a millisecond counts for
    const int busy = std::atoi(argv[1]), at = std::atoi(argv[2]); speed = std::atoi(argv[3]);
    (void) GetTickCount64();
    std::thread probe([&] { IdentifyGpu::updateD3d12Capabilities(busy); });
    Sleep(at);
    IdentifyGpu::updateD3d12Capabilities(0);      // what goes before every creation of a device
    adapterDevice.AddRef();                       // the game's device
    adapterDevice.game = true;
    probe.join();
    std::printf("%ld %d\n", adapterDevice.refs.load(), int(adapterDevice.freed.load()));
}
'''
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'probe'
    built = subprocess.run(['g++', '-std=c++20', '-O1', '-pthread', '-w', '-include', 'cstdlib', '-x', 'c++', '-', '-o', exe],
                           input=program, text=True, capture_output=True)
    assert built.returncode == 0, built.stderr[:3000]
    for name, busy, at, speed in [('a device made during the probe', 80, 10, 1), ('one made after it', 5, 60, 1),
                                  ('a probe that takes longer than two seconds', 300, 5, 20)]:
        for _ in range(10):
            refs, freed = map(int, subprocess.check_output([exe, str(busy), str(at), str(speed)], text=True).split())
            if refs < 1 or freed:
                break
        expect('GPU probe: ' + name, refs >= 1 and not freed, f'references left to the game {refs}, freed in use {freed}')

    # 2 ------------------------------------------------------------------------------------------------------------------
    bridge, ngx = text('dlssnr/amd/AmdBridge.cpp'), text('inputs/NVNGX_DLSS_Dx12.cpp')
    owners = re.findall(r'^(?:static )?std::unique_ptr<[^;(]+> \w+;', bridge, re.M)
    owners += re.findall(r'^static ankerl::[^;=]+IFeature_Dx12[^;=]*> \w+;', ngx, re.M)
    expect('exit: no owner of D3D12 objects is destroyed with the process', not owners, '; '.join(o[:70] for o in owners))
    kept = re.search(r'^template <typename T> std::unique_ptr<T>& Kept\(\).*$', bridge, re.M)
    if kept:
        source = ('#include <cstdio>\n#include <memory>\n' + kept[0] + '\nstruct Texture { ~Texture() { std::puts("released"); } };\n'
                  'auto& held = Kept<Texture>();\nint main() { held = std::make_unique<Texture>(); std::puts(held ? "held" : ""); }\n')
        subprocess.run(['g++', '-std=c++20', '-x', 'c++', '-', '-o', Path(folder) / 'kept'], input=source, text=True, check=True)
        said = subprocess.check_output([Path(folder) / 'kept'], text=True).split()
        expect('exit: what Kept holds outlives main', said == ['held'], str(said))

# 3 ----------------------------------------------------------------------------------------------------------------------
config = text('Config.cpp')
read, saved = {}, {}
for m in re.finditer(r'(\w+)\s*\.\s*set_from_config\(\s*read\w+\(\s*"([^"]+)"\s*,\s*"([^"]+)"', config):
    read.setdefault((m[2], m[3]), set()).add(m[1])
for m in re.finditer(r'ini\.SetValue\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,([^;]*);', config):
    saved.setdefault((m[1], m[2]), set()).update(re.findall(r'Instance\(\)\s*->\s*(\w+)', m[3]))
every = set(re.findall(r'read\w+(?:<\w+>)?\(\s*"([^"]+)"\s*,\s*"([^"]+)"', config))
every |= {('DlssNr', k) for k in re.findall(r'^MZR_[FUB]\((\w+)', text('dlssnr/backend/MochizukiRenoKeys.inc'), re.M)}   # read by table
wrong = [f'{s}.{k}: read into {read[s, k]}, saved from {saved[s, k]}' for s, k in sorted(read)
         if saved.get((s, k)) and not read[s, k] & saved[s, k]]
lost = [f'{s}.{k}' for s, k in sorted(saved) if (s, k) not in every]
expect('settings: read into the field they are saved from', not wrong, '; '.join(wrong))
expect('settings: every saved name is read', not lost, ', '.join(lost))

# 4 ----------------------------------------------------------------------------------------------------------------------
state = text('State.h')
flags = ('skipDxgiLoadChecks', 'skipParentWrapping', 'vulkanSkipHooks', 'vulkanCreatingSC')
scopes = ('ScopedSkipDxgiLoadChecks', 'ScopedSkipParentWrapping', 'ScopedSkipVulkanHooks', 'ScopedVulkanCreatingSC')
instance = cut(state, '    static State& Instance()\n', '\n    }\n')
once = cut(state, '    inline static constinit std::atomic<State*> _instance', '\n    }\n') if 'InitializeInstance' in state else ''
program = '#include <atomic>\n#include <cstdio>\n#include <semaphore>\n#include <thread>\n#define __declspec(x) __attribute__((x))\nclass State\n{\n  public:\n'
program += instance + '\n'.join(re.search(rf'^ *(?:inline static thread_local )?bool {f} = false;$', state, re.M)[0] for f in flags)
program += '\n  private:\n' + once + '\n    State() = default;\n};\n' + '\n'.join(cut(state, f'class {s}\n', '\n};\n') for s in scopes)
program += "\nstatic int other, stuck;\n"
for flag, scope in zip(flags, scopes):
    program += f'static void {scope}Test() {{ std::binary_semaphore a {{ 0 }}, b {{ 0 }}, c {{ 0 }};\n' \
               f'  std::thread one([&] {{ {{ {scope} s; a.release(); b.acquire(); }} c.release(); }});\n' \
               f'  std::thread two([&] {{ a.acquire(); other += State::Instance().{flag}; {{ {scope} s; b.release(); c.acquire(); }}\n' \
               f'    stuck += State::Instance().{flag}; }});\n  one.join(); two.join(); State::Instance().{flag} = false; }}\n'
program += 'int main() { ' + ' '.join(f'{s}Test();' for s in scopes) + ' std::printf("%d %d\\n", other, stuck); }\n'
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'flags'
    built = subprocess.run(['g++', '-std=c++20', '-O1', '-pthread', '-w', '-x', 'c++', '-', '-o', exe], input=program, text=True,
                           capture_output=True)
    assert built.returncode == 0, built.stderr[:3000]
    other, stuck = map(int, subprocess.check_output([exe], text=True, timeout=60).split())
    expect('flags: up only for the thread that raised them', other == 0, f'{other} of {len(flags)} seen by another thread')
    expect('flags: down again after two threads overlapped', stuck == 0, f'{stuck} of {len(flags)} stayed up')
    # The object code of Instance() itself: no call that guards a static
    code = 'class State { public: ' + instance + ' int x; private: ' + once + ' State() : x(rand()) {} };\nint use() { return State::Instance().x; }\n'
    built = subprocess.run(['g++', '-std=c++20', '-O2', '-S', '-w', '-D__declspec(x)=__attribute__((x))', '-include', 'atomic', '-include',
                            'cstdlib', '-x', 'c++', '-', '-o', '-'], input=code, text=True, capture_output=True)
    assert built.returncode == 0, built.stderr[:3000]
    use = cut(built.stdout, '_Z3usev:', '.size')
    expect('State: ready without the guard of a static', '__cxa_guard' not in use and '_ZGV' not in use)

# 5 ----------------------------------------------------------------------------------------------------------------------
ffx, d3d11 = text('proxies/FfxApi_Proxy.h'), text('hooks/D3D11_Hooks.cpp')
places = [m.start() for m in re.finditer(r'contextToType(?:\[|\.contains|\.erase|\.find|\.extract)', ffx)]
bare = [p for p in places if 'std::scoped_lock lock(contextToTypeMutex);' not in ffx[max(0, p - 420):p]]
expect('threads: the FFX context table is locked', places and not bare, f'{len(bare)} of {len(places)} uses bare')
hook = cut(d3d11, 'static void HookToDeviceLocal(ID3D11Device* InDevice)\n{', '\n}\n')
expect('threads: one thread at a time hooks the D3D11 device',
       'std::scoped_lock' in hook and hook.index('std::scoped_lock') < hook.index('o_CreateSamplerState != nullptr'))
expect('threads: a nested D3D11 creation is known by its thread', 'static thread_local bool _skipDx11Create' in d3d11)

if args.expect_red:
    print('RED:', failed)
    sys.exit(0 if len(failed) >= 10 else 1)
sys.exit(1 if failed else 0)
