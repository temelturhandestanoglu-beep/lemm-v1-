// Target-only Win32 fault controls. None are linked into OptiScaler.
#pragma once
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cassert>
#include <string>

namespace NativeFixture {
inline ULONG_PTR faultAddress{};
inline bool restrictSection{}, damageDeletionCandidate{};
inline unsigned deniedSections{};
inline std::wstring damagedPath;

inline void InPage(ULONG_PTR address) noexcept {
    const ULONG_PTR parameters[]{0,address,0xc0000185};
    RaiseException(EXCEPTION_IN_PAGE_ERROR,0,3,parameters);
}
inline BOOL WINAPI SampleClock(LARGE_INTEGER* sample){
    if(faultAddress) InPage(faultAddress);
    return QueryPerformanceCounter(sample);
}
inline HANDLE WINAPI Section(HANDLE file,LPSECURITY_ATTRIBUTES attr,DWORD protection,DWORD high,DWORD low,LPCWSTR name){
    if(!restrictSection) return CreateFileMappingW(file,attr,protection,high,low,name);
    HANDLE readonly{};
    assert(DuplicateHandle(GetCurrentProcess(),file,GetCurrentProcess(),&readonly,GENERIC_READ,FALSE,0));
    HANDLE mapping=CreateFileMappingW(readonly,attr,protection,high,low,name);
    DWORD error=GetLastError();
    CloseHandle(readonly);
    assert(!mapping && error==ERROR_ACCESS_DENIED);
    ++deniedSections;
    SetLastError(error);
    return mapping;
}
inline HANDLE WINAPI Open(LPCWSTR path,DWORD access,DWORD share,LPSECURITY_ATTRIBUTES attrs,DWORD creation,DWORD flags,HANDLE templ){
    if(damageDeletionCandidate && (access&DELETE)){
        damageDeletionCandidate=false;
        // At the production re-open boundary replace a validated header with an unpublished one.
        HANDLE changed=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
        assert(changed!=INVALID_HANDLE_VALUE);
        DWORD zero=0,written=0;assert(WriteFile(changed,&zero,4,&written,nullptr) && written==4);
        CloseHandle(changed);
        damagedPath=path;
    }
    return CreateFileW(path,access,share,attrs,creation,flags,templ);
}
}
