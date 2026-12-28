"""Run the product BuildMarker in overlapping child processes. Windows uses the native Win32 API.
On Linux only the Win32 file calls are adapted to nonblocking POSIX opens. No game, GPU, or DLL needed.
Pass --source - to test a version of MochizukiNrRuntime.cpp piped to stdin without changing the tree.
"""
import argparse
import contextlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[2]
default = root / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', default=str(default))
args = parser.parse_args()
source = sys.stdin.read() if args.source == '-' else Path(args.source).read_text(encoding='utf-8-sig')
start = source.index('    struct BuildMarker\n')
marker = source[start:source.index('\n    };', start) + len('\n    };')]

cpp = r'''
#include <algorithm>
#include <cerrno>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <string_view>
namespace fs = std::filesystem;
std::wstring DataDirectory() { return L"."; }
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
using DWORD = unsigned;
constexpr DWORD INVALID_FILE_ATTRIBUTES = ~0u, DELETE = 1, FILE_READ_ATTRIBUTES = 2,
    CREATE_NEW = 1, OPEN_EXISTING = 3, OPEN_ALWAYS = 4, FILE_ATTRIBUTE_NORMAL = 128,
    FILE_FLAG_OPEN_REPARSE_POINT = 0x200000, FILE_ATTRIBUTE_REPARSE_POINT = 0x400,
    FILE_ATTRIBUTE_DIRECTORY = 16, ERROR_ALREADY_EXISTS = 183, ERROR_FILE_EXISTS = 80;
constexpr int TRUE = 1, FileDispositionInfo = 4;
struct FILE_DISPOSITION_INFO { int DeleteFile; };
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes, nFileSizeHigh, nFileSizeLow, nNumberOfLinks; };
struct File { int fd; std::string path; };
using HANDLE = File*;
constexpr HANDLE INVALID_HANDLE_VALUE = nullptr;
DWORD errorCode;
DWORD GetLastError() { return errorCode; }
DWORD GetCurrentProcessId() { return getpid(); }
std::string native(const fs::path& p) {
    auto s=p.string();
    std::replace(s.begin(),s.end(),'\\','/');
    return s;
}
// Legacy marker calls, retained so the same test reproduces the failure before the fix.
DWORD GetFileAttributesW(const wchar_t* p) { return access(native(p).c_str(),F_OK) ? INVALID_FILE_ATTRIBUTES : 0; }
FILE* _wfopen(const wchar_t* p, const wchar_t*) { return fopen(native(p).c_str(),"wb"); }
bool DeleteFileW(const wchar_t* p) { return !unlink(native(p).c_str()); }
HANDLE CreateFileW(const fs::path& p, DWORD mode, DWORD share, void*, DWORD create, DWORD flags, void*) {
    if (!(mode & DELETE) || share) std::abort();
    auto name=native(p);
    int options=O_RDWR | ((flags & FILE_FLAG_OPEN_REPARSE_POINT) ? O_NOFOLLOW : 0);
    int fd=-1;
    errorCode=0;
    if (create!=OPEN_EXISTING) {
        fd=open(name.c_str(),options|O_CREAT|O_EXCL,0600);
        if(fd<0 && errno==EEXIST) errorCode=create==OPEN_ALWAYS ? ERROR_ALREADY_EXISTS : ERROR_FILE_EXISTS;
    }
    if (create==OPEN_EXISTING || (create==OPEN_ALWAYS && errorCode==ERROR_ALREADY_EXISTS))
        fd=open(name.c_str(),options);
    if (fd<0) return nullptr;
    if(flock(fd,LOCK_EX|LOCK_NB)) { close(fd); return nullptr; }
    return new File{fd,name};
}
bool GetFileInformationByHandle(HANDLE h, BY_HANDLE_FILE_INFORMATION* info) {
    struct stat st{};
    if(fstat(h->fd,&st)) return false;
    *info={S_ISREG(st.st_mode)?0u:FILE_ATTRIBUTE_REPARSE_POINT,0u,DWORD(st.st_size),DWORD(st.st_nlink)};
    return true;
}
bool SetFileInformationByHandle(HANDLE h, int op, FILE_DISPOSITION_INFO* info, DWORD bytes) {
    if (op!=FileDispositionInfo || !info->DeleteFile || bytes!=sizeof(*info)) std::abort();
    return !unlink(h->path.c_str());
}
void CloseHandle(HANDLE h) { close(h->fd); delete h; }
#endif
''' + marker + r'''
int main(int argc, char**) {
    try {
        if (argc>1)
            std::ofstream("dlssnr-amd/build.pending." + std::to_string(GetCurrentProcessId()) + ".0").close();
        BuildMarker owner;
        const auto ready = "ready." + std::to_string(GetCurrentProcessId());
        std::ofstream(ready+".tmp") << int(owner.lastDied);
        fs::rename(ready+".tmp", ready);
        std::string command;
        if(!std::getline(std::cin,command)) return 10;
        if(command=="crash") std::_Exit(23); // No stack unwinding, OS releases this process's handles.
        if(command=="throw") throw 42;
        if(command=="nested") { BuildMarker second; return second.lastDied ? 11 : 0; }
        return command=="ok" ? 0 : 12;
    } catch(int) { return 0; }
}
'''


def run(folder):
    source = folder / 'marker.cpp'
    source.write_text(cpp, encoding='utf-8')
    exe = folder / ('marker.exe' if os.name == 'nt' else 'marker')
    if os.name == 'nt' and shutil.which('cl'):
        command = ['cl', '/nologo', '/std:c++20', '/EHsc', '/utf-8', '/D_CRT_SECURE_NO_WARNINGS',
                   'marker.cpp', '/Fe:marker.exe']
    else:
        command = [os.environ.get('CXX', 'g++'), '-std=c++20', '-Wall', '-Wextra', '-Werror',
                   'marker.cpp', '-o', str(exe)]
    subprocess.run(command, cwd=folder, check=True)
    data = folder / 'dlssnr-amd'
    data.mkdir()
    failures = []

    def check(condition, what):
        if not condition:
            failures.append(what)
            print('FAIL', what)

    @contextlib.contextmanager
    def job(label, expected=False, finish='ok', recycled=False):
        command = [str(exe), 'recycled'] if recycled else [str(exe)]
        child = subprocess.Popen(command, cwd=folder, stdin=subprocess.PIPE, text=True)
        try:
            ready = folder / f'ready.{child.pid}'
            deadline = time.monotonic() + 10
            while not ready.exists() or not ready.stat().st_size:
                if child.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f'{label}: worker exited or blocked waiting on a peer')
                time.sleep(.01)
            observed = int(ready.read_text())
            ready.unlink()
            check(observed == expected, f'{label}: lastDied={observed}, expected {int(expected)}')
            yield
            child.communicate(finish + '\n', timeout=10)
            check(child.returncode == (23 if finish == 'crash' else 0), f'{label}: exit={child.returncode}')
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()

    def once(*args, **kwargs):
        with job(*args, **kwargs):
            pass

    with job('live A'):
        with job('live B'):
            check(len(list(data.iterdir())) == 2, 'each live build owns a marker')
        check(len(list(data.iterdir())) == 1, 'B finishing must not remove live A')
    check(not list(data.iterdir()), 'normal completion cleans up')
    once('same-process overlap', finish='nested')
    once('regular build exception', finish='throw')
    once('clean after handled exception')
    with job('live survivor'):
        once('peer during live build', finish='crash')
    once('peer crash survives other destructor', expected=True)
    once('crash diagnostic consumed once')
    once('lone crash', finish='crash')
    with job('first observer', expected=True):
        once('second observer')
    once('recycled PID with a stale first job', expected=True, recycled=True)
    once('recycled PID recovered')
    with job('unrelated live host'):
        (data / 'build.failed').touch()
    once('legacy failure survives unrelated completion', expected=True)
    for name in ('build.failed', 'build.pending'):
        (data / name).touch()
        once(f'legacy {name}', expected=True)
        once('after legacy recovery')
    check(not list(data.iterdir()), 'no stale files after recovery')
    data.rename(folder / 'recovered')
    once('missing data directory')
    data.mkdir()
    for name in ('build.pending.backup', 'build.pending.1.2.tmp', 'build.pending.1.2', 'other.cache'):
        (data / name).write_bytes(b'keep')
    decoy = data / 'build.pending.3.4'
    decoy.mkdir()
    (data / 'build.pending.5.x').touch()
    once('ignore unrelated files')
    check(len(list(data.iterdir())) == 6 and decoy.is_dir(), 'no unrelated files removed')
    check((data / 'build.pending.1.2').read_bytes() == b'keep', 'nonempty marker preserved')
    if failures:
        raise SystemExit(f'BuildMarker: {len(failures)} failures')
    print('PASS BuildMarker: overlapping processes, nested jobs, clean/exception/crash exits, '
          'PID reuse, legacy markers, missing directory and unrelated files (' + ('Win32' if os.name == 'nt' else 'POSIX file adapter') + ')')


with tempfile.TemporaryDirectory() as tmp:
    run(Path(tmp))
