#pragma once
#include <cstdint>
// Deliberately fail if the rejected-settings path reaches any Win32 operation.
using DWORD=std::uint32_t;using LONG=long;using HANDLE=void*;
inline int nativeSettingsApiCalls=0;
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
inline constexpr int FALSE=0;
inline constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4,CREATE_NEW=1,FILE_ATTRIBUTE_NORMAL=0,
    MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8,ERROR_FILE_NOT_FOUND=2,ERROR_FILE_EXISTS=80,ERROR_ALREADY_EXISTS=183;
inline DWORD GetLastError(){++nativeSettingsApiCalls;return 5;}
inline DWORD GetCurrentProcessId(){++nativeSettingsApiCalls;return 123;}
inline LONG InterlockedIncrement(volatile LONG* v){++nativeSettingsApiCalls;return *v+1;}
template<class C> HANDLE CreateFileW(const C*,DWORD,DWORD,void*,DWORD,DWORD,void*){++nativeSettingsApiCalls;return INVALID_HANDLE_VALUE;}
inline int CloseHandle(HANDLE){++nativeSettingsApiCalls;return 0;}
template<class C> int CopyFileW(const C*,const C*,int){++nativeSettingsApiCalls;return 0;}
template<class C> int MoveFileExW(const C*,const C*,DWORD){++nativeSettingsApiCalls;return 0;}
template<class C> int DeleteFileW(const C*){++nativeSettingsApiCalls;return 0;}
template<class C> int WritePrivateProfileStringW(const wchar_t*,const wchar_t*,const wchar_t*,const C*){++nativeSettingsApiCalls;return 0;}
