#!/usr/bin/env python3
"""Check shipped OptiScaler NGX discovery/trust/export hooks on real Windows.

Uses the supplied core and official SR carrier in isolated child processes.
No graphics device or Streamline/ANR feature is initialized by this test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def child(runtime, missing):
    import ctypes as c
    from ctypes import wintypes as w

    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.GetFileAttributesW.argtypes = [w.LPCWSTR]
    kernel.GetFileAttributesW.restype = w.DWORD
    kernel.LoadLibraryExW.argtypes = [w.LPCWSTR, w.HANDLE, w.DWORD]
    kernel.LoadLibraryExW.restype = w.HMODULE
    kernel.GetProcAddress.argtypes = [w.HMODULE, c.c_char_p]
    kernel.GetProcAddress.restype = c.c_void_p
    core = c.WinDLL(str(runtime / 'OptiScaler.dll'))
    boundary = kernel.GetProcAddress(core._handle, b'OptiScalerHostPresentBoundary')
    assert boundary, 'Patched host present-boundary export is missing'
    boundary_call = c.CFUNCTYPE(c.c_uint32, c.c_void_p, c.c_uint64)(boundary)
    assert boundary_call(None, 0) == 0, 'Null host wrapper was not rejected'
    phantom = str(runtime / 'nvngx.dll')
    attributes = kernel.GetFileAttributesW(phantom)
    attributes_error = c.get_last_error()
    result = dict(carrier_present=not missing, attributes=attributes,
                  attributes_error=attributes_error, core_loaded=bool(core._handle),
                  core_exports_routed=False, file_open_routed=False, trust_routed=False,
                  crypt_query_routed=False, feature_initialized=False,
                  host_boundary_export=True, null_host_wrapper_rejected=True)
    if missing:
        assert attributes == 0xffffffff, 'Missing carrier did not reproduce the NGX pre-load file rejection'
        assert attributes_error == 2, 'Expected ERROR_FILE_NOT_FOUND before the NGX loader converts it to 126'
        result['passed'] = True
        print(json.dumps(result), flush=True)
        os._exit(0)

    assert attributes == 32, 'OptiScaler did not expose nvngx.dll to the NGX file gate'
    assert kernel.GetFileAttributesW(str(runtime / 'nvngx.dll_dlssnr.dll')) == 0xffffffff, 'NR forwarder was spoofed'
    kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    kernel.CreateFileW.restype = w.HANDLE
    kernel.ReadFile.argtypes = [w.HANDLE, c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.c_void_p]
    kernel.ReadFile.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.CreateFileW(phantom, 0x80000000, 1, None, 3, 0, None)
    assert handle not in (None, c.c_void_p(-1).value), 'NGX file-open hook did not select signed carrier'
    header, count = c.create_string_buffer(4096), w.DWORD()
    assert kernel.ReadFile(handle, header, len(header), c.byref(count), None)
    kernel.CloseHandle(handle)
    with (runtime / 'OptiScaler/streamline/nvngx_dlss.dll').open('rb') as stream:
        assert header.raw[:count.value] == stream.read(count.value), 'File-open hook selected wrong bytes'
    result['file_open_routed'] = True

    crypt = c.WinDLL('crypt32', use_last_error=True)
    crypt.CryptQueryObject.argtypes = [w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.DWORD,
                                       c.POINTER(w.DWORD), c.POINTER(w.DWORD), c.POINTER(w.DWORD),
                                       c.POINTER(c.c_void_p), c.POINTER(c.c_void_p), c.c_void_p]
    crypt.CryptQueryObject.restype = w.BOOL
    encoding, content, form = w.DWORD(), w.DWORD(), w.DWORD()
    store, message = c.c_void_p(), c.c_void_p()
    name = c.create_unicode_buffer(phantom)
    assert crypt.CryptQueryObject(1, c.cast(name, c.c_void_p), 1 << 10, 2, 0,
                                 c.byref(encoding), c.byref(content), c.byref(form),
                                 c.byref(store), c.byref(message), None), 'NGX certificate query did not route'
    crypt.CertCloseStore.argtypes = [c.c_void_p, w.DWORD]
    crypt.CryptMsgClose.argtypes = [c.c_void_p]
    if store.value:
        crypt.CertCloseStore(store, 0)
    if message.value:
        crypt.CryptMsgClose(message)
    result['crypt_query_routed'] = True

    class GUID(c.Structure):
        _fields_ = [('a', w.DWORD), ('b', w.WORD), ('d', w.WORD), ('tail', c.c_ubyte * 8)]

    class FileInfo(c.Structure):
        _fields_ = [('size', w.DWORD), ('path', w.LPCWSTR), ('handle', w.HANDLE), ('subject', c.c_void_p)]

    class TrustData(c.Structure):
        _fields_ = [('size', w.DWORD), ('policy', c.c_void_p), ('sip', c.c_void_p),
                    ('ui', w.DWORD), ('revocation', w.DWORD), ('choice', w.DWORD),
                    ('file', c.POINTER(FileInfo)), ('action', w.DWORD), ('state', w.HANDLE),
                    ('url', w.LPWSTR), ('flags', w.DWORD), ('context', w.DWORD), ('signature', c.c_void_p)]

    action = GUID(0x00aac56b, 0xcd44, 0x11d0, (c.c_ubyte * 8)(0x8c, 0xc2, 0x00, 0xc0, 0x4f, 0xc2, 0x95, 0xee))
    file = FileInfo(c.sizeof(FileInfo), phantom, None, None)
    data = TrustData()
    data.size, data.ui, data.choice, data.file, data.flags = c.sizeof(data), 2, 1, c.pointer(file), 0x1010
    trust = c.WinDLL('wintrust', use_last_error=True)
    trust.WinVerifyTrust.argtypes = [w.HWND, c.POINTER(GUID), c.POINTER(TrustData)]
    trust.WinVerifyTrust.restype = c.c_long
    status = trust.WinVerifyTrust(None, c.byref(action), c.byref(data))
    result['trust_status'] = status
    assert status == 0, 'NGX signed-carrier trust verification failed: ' + hex(status & 0xffffffff)
    result['trust_routed'] = True

    routed = kernel.LoadLibraryExW(phantom, None, 0)
    assert routed == core._handle, 'NGX core request did not return the OptiScaler module'
    for symbol in (b'NVSDK_NGX_D3D12_Init', b'NVSDK_NGX_D3D12_GetCapabilityParameters',
                   b'NVSDK_NGX_D3D12_CreateFeature', b'NVSDK_NGX_D3D12_EvaluateFeature'):
        address = kernel.GetProcAddress(routed, symbol)
        assert address and address == kernel.GetProcAddress(core._handle, symbol), 'NGX export not owned by OptiScaler'
    result['core_exports_routed'] = result['passed'] = True
    print(json.dumps(result), flush=True)
    os._exit(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path)
    parser.add_argument('--carrier', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--child', type=Path)
    parser.add_argument('--missing', action='store_true')
    args = parser.parse_args()
    if os.name != 'nt':
        raise RuntimeError('This smoke requires actual Windows')
    if args.child:
        child(args.child.resolve(), args.missing)
        return
    assert args.core and args.carrier and args.out
    core, carrier = args.core.resolve(), args.carrier.resolve()
    assert sha(carrier) == 'd00b5b0ab29c3ca101b70c3a5ecb3a01b7ef33766a3383a28a18623083e6123e', 'Unpinned carrier'
    result = dict(windows_executed=True, gpu_executed=False, feature_initialized=False,
                  scope='Native production file, certificate, trust and NGX export routing; not Streamline/ANR feature initialization',
                  core_sha256=sha(core), carrier_sha256=sha(carrier), passed=False, cases=[])
    for missing in (True, False):
        with tempfile.TemporaryDirectory(prefix='ngx-bootstrap-') as temp:
            runtime = Path(temp)
            shutil.copyfile(core, runtime / 'OptiScaler.dll')
            target = runtime / 'OptiScaler/streamline/nvngx_dlss.dll'
            target.parent.mkdir(parents=True)
            if not missing:
                shutil.copyfile(carrier, target)
            (runtime / 'OptiScaler.ini').write_text(
                '[Libraries]\nOptiDllPath=' + str(runtime / 'OptiScaler') + '\n'
                '[FrameGen]\nFGInput=Upscaler\nFGOutput=dlssg\nFGNvngxReplacement=none\n'
                '[Plugins]\nLoadAsiPlugins=false\nLoadReShade=false\nLoadSpecialK=false\n'
                '[Inputs]\nEnableDlssInputs=true\nEnableFsr2Inputs=false\nEnableFsr3Inputs=false\n'
                '[Hotfix]\nCheckForUpdate=false\n[Log]\nLogLevel=0\nLogToFile=true\n', encoding='utf-8')
            command = [sys.executable, str(Path(__file__).resolve()), '--child', str(runtime)]
            if missing:
                command.append('--missing')
            run = subprocess.run(command, cwd=runtime, capture_output=True, text=True, timeout=60)
            try:
                child_result = json.loads(run.stdout.strip().splitlines()[-1])
            except (IndexError, ValueError):
                child_result = {}
            result['cases'].append(dict(case='missing-carrier' if missing else 'signed-carrier',
                exit_code=run.returncode, output=run.stdout, error=run.stderr, result=child_result))
            args.out.parent.mkdir(parents=True, exist_ok=True)
            log = runtime / 'OptiScaler.log'
            if log.exists():
                shutil.copyfile(log, args.out.with_name(args.out.stem + ('-missing.log' if missing else '-signed.log')))
    result['passed'] = all(row['exit_code'] == 0 and row['result'].get('passed') is True
                           for row in result['cases'])
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    if not result['passed']:
        raise RuntimeError('Native NGX bootstrap gate failed; see ' + str(args.out))


if __name__ == '__main__':
    main()
