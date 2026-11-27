#pragma once
// Declarations for unused Windows wrappers in the actual nr_path_win.hpp.
// The tests execute its complete profile parser and real stdio/UTF conversion;
// no platform file, module or directory wrapper is called or simulated.
#include <cstdint>
using DWORD = std::uint32_t;
using BOOL = int;
using HMODULE = void*;
using HANDLE = void*;
struct SECURITY_ATTRIBUTES {};
struct WIN32_FILE_ATTRIBUTE_DATA {};
struct WIN32_FIND_DATAW { DWORD dwFileAttributes; wchar_t cFileName[260]; };
inline constexpr int MAX_PATH = 260;
inline constexpr unsigned CP_UTF8 = 65001;
inline constexpr int GetFileExInfoStandard = 0;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(std::intptr_t(-1))
DWORD GetModuleFileNameW(HMODULE,wchar_t*,DWORD);
int WideCharToMultiByte(unsigned,DWORD,const wchar_t*,int,char*,int,const char*,BOOL*);
DWORD GetFileAttributesW(const wchar_t*);
DWORD GetLastError();
void SetLastError(DWORD);
BOOL GetFileAttributesExW(const wchar_t*,int,WIN32_FILE_ATTRIBUTE_DATA*);
BOOL CopyFileW(const wchar_t*,const wchar_t*,BOOL);
BOOL CreateDirectoryW(const wchar_t*,SECURITY_ATTRIBUTES*);
HANDLE CreateFileW(const wchar_t*,DWORD,DWORD,SECURITY_ATTRIBUTES*,DWORD,DWORD,HANDLE);
HANDLE FindFirstFileW(const wchar_t*,WIN32_FIND_DATAW*);
BOOL FindNextFileW(HANDLE,WIN32_FIND_DATAW*);
BOOL FindClose(HANDLE);
