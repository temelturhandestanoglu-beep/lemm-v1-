#!/usr/bin/env python3
"""Execute full FGPresent plus real wrapper/owner bodies at controlled SDK boundaries.

The SDK double's IUnknown delegates to the inner wrapper, matching the exact
1.3.1.78 DLL QI implementation. No SDK, Windows, DXGI or GPU execution is claimed.
"""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys

p = argparse.ArgumentParser()
p.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
p.add_argument('--out', type=Path, required=True)
p.add_argument('--source-ref', help='Extract production bodies from this git ref instead of the working tree')
p.add_argument('--present-lock', action='store_true', help='Run mutex-enabled HF7 admission and lifetime cases')
a = p.parse_args()
a.source, a.out = a.source.resolve(), a.out.resolve()
a.out.mkdir(parents=True, exist_ok=True)
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from test_com_init104 import function

def read(path):
    if a.source_ref:
        return subprocess.check_output(['git', 'show', a.source_ref + ':' + path], cwd=a.source, text=True)
    return (a.source / path).read_text()

# Reuse only the COM/Win32 boundary declarations from the prior admission suite.
# Its @ markers still receive verbatim production bodies below.
fixture = (here / 'xefg_present_admission104.cpp.in').read_text().split('int main(int argc,char** argv){')[0]
start, end = fixture.index('enum class FGOutput'), fixture.index('namespace Util')
fixture = fixture[:start] + '@SUPPORT@\n' + fixture[end:]
fixture = fixture.replace('struct ID3D11Device: IUnknown {};', '''struct ID3D11DeviceContext: IUnknown {};
struct ID3D11Device: IUnknown { void GetImmediateContext(ID3D11DeviceContext** out){*out=nullptr;} };
struct ID3D12Device: IUnknown {};
struct DXGI_SWAP_CHAIN_DESC {struct {unsigned Width=1920,Height=1080;} BufferDesc;HWND OutputWindow=nullptr;};''')
fixture = fixture.replace('struct IDXGISwapChain: IDXGIDeviceSubObject {', '''struct IDXGISwapChain: IDXGIDeviceSubObject {
 HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC* out){*out={};return S_OK;}
 unsigned GetCurrentBackBufferIndex(){return 0;}''')
fixture += (here / 'xefg_shared_owner104.cpp.in').read_text()
if a.present_lock:
    fixture = fixture[:fixture.index('int main(int argc,char** argv){')] + (here / 'fg_present_lock_hf7.cpp.in').read_text()
fixture = fixture.replace('@SUPPORT@', (here / 'xefg_shared_owner104_support.h').read_text())

swap = 'OptiScaler/wrapped/wrapped_swapchain.cpp'
life = 'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h'
xf = 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp'
items = {
    'CTOR': (swap, 'WrappedIDXGISwapChain4::WrappedIDXGISwapChain4('),
    'DTOR': (swap, 'WrappedIDXGISwapChain4::~WrappedIDXGISwapChain4()'),
    'QI': (swap, 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::QueryInterface('),
    'ADDREF': (swap, 'ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::AddRef('),
    'PRESENT': (swap, 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::Present('),
    'PRESENTIMPL': (swap, 'HRESULT WrappedIDXGISwapChain4::PresentImpl('),
    'PRESENT1': (swap, 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::Present1('),
    'PRESENT1IMPL': (swap, 'HRESULT WrappedIDXGISwapChain4::Present1Impl('),
    'IDENTITY': (life, 'inline std::uintptr_t Identity('),
    'REGISTER': (life, 'inline bool RegisterOwner('),
    'OWNEROF': (life, 'inline std::optional<OwnerSnapshot> OwnerOf('),
    'SCOPES': (life, 'namespace OwnerScopes'),
    'FORWARD': (life, 'class NativeForwardScope'),
    'RESIZEFORWARD': (life, 'class ResizeForwardScope'),
    'PRESENTSCOPE': (life, 'class PresentScope'),
    'MAINTENANCE': (life, 'class MaintenanceScope'),
    'PACING': ('OptiScaler/menu/menu_overlay_dx.cpp', 'void MenuOverlayDx::SpaceFrameGenerationPresent('),
    'FGREGISTER': ('OptiScaler/hooks/FG_Hooks.cpp', 'static bool RegisterFGLifecycleOwner('),
    'FGPRESENT': ('OptiScaler/hooks/FG_Hooks.cpp', 'HRESULT FGHooks::FGPresent('),
    'NESTED': ('OptiScaler/hooks/FG_Hooks.cpp', 'static HRESULT ForwardNestedPresent('),
    'HKPRESENT': ('OptiScaler/hooks/FG_Hooks.cpp', 'HRESULT FGHooks::hkFGPresent('),
    'HKPRESENT1': ('OptiScaler/hooks/FG_Hooks.cpp', 'HRESULT FGHooks::hkFGPresent1('),
    'PRESENTIDENTITY': (xf, 'std::uintptr_t XeFG_Dx12::PresentOwnerIdentity('),
    'QUALIFY': (xf, 'XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource('),
    'NATIVEKEY': ('OptiScaler/framegen/xefg/XeFG_Dx12.h', 'xefg::NativePresentKey NativeKey('),
}
manifest = []
for marker, (path, signature) in items.items():
    text = read(path)
    body = function(text, signature)
    manifest.append({'path': path, 'signature': signature,
                     'line': text[:text.index(signature)].count('\n') + 1,
                     'sha256': hashlib.sha256(body.encode()).hexdigest()})
    fixture = fixture.replace('@' + marker + '@', body + (';' if signature.startswith('class ') else ''))

# A new entry qualifier is extracted when present; it is not substituted into
# older production FGPresent bodies, so their RED remains an exact old-body run.
header = read('OptiScaler/framegen/xefg/XeFG_Dx12.h')
entry_signature = 'bool IsSdkPresentEntry('
if entry_signature in header:
    body = function(header, entry_signature)
    fixture = fixture.replace('@SDKENTRY@', body)
    manifest.append({'path': 'OptiScaler/framegen/xefg/XeFG_Dx12.h', 'signature': entry_signature,
                     'sha256': hashlib.sha256(body.encode()).hexdigest()})
else:
    fixture = fixture.replace('@SDKENTRY@', '')
key_signature = 'xefg::NativePresentKey SdkPresentKey('
if key_signature in header:
    body = function(header, key_signature)
    fixture = fixture.replace('@SDKENTRYKEY@', body)
    manifest.append({'path': 'OptiScaler/framegen/xefg/XeFG_Dx12.h', 'signature': key_signature,
                     'sha256': hashlib.sha256(body.encode()).hexdigest()})
    fixture = '#define XEFG_SHARED_ROLES_104\n' + fixture
else:
    fixture = fixture.replace('@SDKENTRYKEY@', '')

for path in ['OptiScaler/framegen/lifecycle/FrameBundle.h', 'OptiScaler/OwnedMutex.h',
             'OptiScaler/framegen/xefg/XeFGPresentObservation.h', 'OptiScaler/hooks/PresentRecursion.h']:
    text = read(path)
    dest = a.out / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)
    manifest.append({'path': path, 'whole_file': True, 'sha256': hashlib.sha256(text.encode()).hexdigest()})
(a.out / 'OwnedMutex.h').write_text(read('OptiScaler/OwnedMutex.h'))
(a.out / 'SysUtils.h').write_text('#pragma once\n')
(a.out / 'actual.cpp').write_text(fixture)
cmd = ['g++', '-std=c++20', '-O1', '-g', '-pthread', '-fsanitize=address,undefined',
       '-fno-sanitize-recover=all', '-no-pie', '-Wl,--wrap=pthread_rwlock_wrlock',
       '-I' + str(a.source / 'OptiScaler'), '-I' + str(a.out), '-I' + str(a.source), str(a.out / 'actual.cpp'), '-o', str(a.out / 'actual')]
compile_result = subprocess.run(cmd, capture_output=True, text=True)
(a.out / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
cases = []
if compile_result.returncode:
    print(compile_result.stderr)
else:
    names = ['distinct-worker-present', 'distinct-worker-present1',
             'shared-same-thread-present', 'shared-same-thread-present1',
             'shared-worker-present', 'shared-worker-present1',
             'shared-nested-worker-present', 'shared-nested-same-thread-present']
    if key_signature in header:
        names += ['shared-native-first-present1', 'shared-second-sdk-present1',
                  'shared-second-physical-present1', 'shared-mixed-maintenance-present1',
                  'shared-worker-maintenance-present1', 'shared-same-thread-maintenance-present1',
                  'shared-sdk-grant-only-present1', 'shared-physical-grant-only-present1',
                  'shared-maintenance-continuation-present1', 'shared-retire-in-qi-present1',
                  'shared-stale-context-present1', 'shared-stale-epoch-present1',
                  'shared-qi-reentry-present', 'shared-qi-reentry-present1',
                  'shared-qi-maintenance-present1', 'shared-unregistered-entry-present1',
                  'shared-plain-alias-present1', 'shared-entry-qualification-present1',
                  'shared-nested-nonblocking-present', 'shared-worker-nonblocking-present1',
                  'shared-nested-probe-present', 'shared-native-busy-present1',
                  'shared-native-removed-present1']
    if a.present_lock:
        names = ['same-555', 'same-1', 'nested-borrow', 'native-guide-borrow', 'native-guide-555',
                 'native-guide', 'worker-output', 'foreign-holder', 'native-throws', 'probe',
                 'nonblocking', 'nonblocking-busy', 'nonblocking-early', 'dlssg-nonblocking', 'paused-suppression',
                 'paused-same-555', 'paused-same-1', 'native-guide-paused-borrow', 'paused-borrow']
    for name in names:
        run = subprocess.run([str(a.out / 'actual'), name], capture_output=True, text=True, timeout=8,
                             env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        (a.out / (name + '.log')).write_text(run.stdout + run.stderr)
        row = {'case': name, 'exit_code': run.returncode}
        if run.stdout.strip():
            try:
                row.update(json.loads(run.stdout))
            except json.JSONDecodeError:
                row['stdout'] = run.stdout
        if run.stderr:
            row['stderr'] = run.stderr
        cases.append(row)
        print(json.dumps(row))
head = subprocess.check_output(['git', 'rev-parse', a.source_ref or 'HEAD'], cwd=a.source, text=True).strip()
result = {'source': str(a.source), 'source_commit': head, 'source_ref': a.source_ref,
          'scope': 'Full unchanged FGPresent/RegisterFGLifecycleOwner and wrapper/owner/pacing bodies; controlled COM/Win32/provider/SDK boundaries; no vendor, Windows, DXGI or GPU execution.',
          'sanitizers': 'ASan/UBSan; LSan disabled because host uses ptrace.',
          'compile_command': cmd, 'compile_exit': compile_result.returncode, 'production': manifest,
          'fixture_sha256': {name: hashlib.sha256((here / name).read_bytes()).hexdigest() for name in [
              'test_xefg_shared_owner104.py', 'xefg_shared_owner104.cpp.in',
              'xefg_shared_owner104_support.h', 'xefg_present_admission104.cpp.in', *(['fg_present_lock_hf7.cpp.in'] if a.present_lock else [])]},
          'cases': cases}
(a.out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
raise SystemExit(compile_result.returncode or int(any(row['exit_code'] for row in cases)))
