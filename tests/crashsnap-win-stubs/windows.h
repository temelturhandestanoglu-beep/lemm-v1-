#pragma once
// Win32 boundary double for the real CrashSnap.cpp. Native SDK builds are a separate gate.
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cwchar>
#include <atomic>
#define WINAPI
#define __declspec(x)
#define __try try
#define __except(x) catch (...)
#define EXCEPTION_EXECUTE_HANDLER 1
#define _TRUNCATE ((std::size_t)-1)
using DWORD = std::uint32_t;
using LONG = std::int32_t;
using ULONG = std::uint32_t;
using BOOL = int;
using WORD = std::uint16_t;
using BYTE = unsigned char;
using SIZE_T = std::size_t;
using ULONG_PTR = std::uintptr_t;
using PVOID = void*;
using LPVOID = void*;
using HANDLE = void*;
using HMODULE = void*;
using LPCWSTR = const wchar_t*;
using FARPROC = void (*)();
constexpr BOOL TRUE = 1, FALSE = 0;
constexpr DWORD MAX_PATH = 260;
constexpr DWORD INFINITE = 0xffffffffu;
constexpr DWORD WAIT_OBJECT_0 = 0, WAIT_TIMEOUT = 258, WAIT_FAILED = 0xffffffffu;
constexpr DWORD GENERIC_WRITE = 0x40000000, CREATE_ALWAYS = 2, FILE_ATTRIBUTE_NORMAL = 0x80;
constexpr DWORD GET_MODULE_HANDLE_EX_FLAG_PIN = 1, GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT = 2,
                GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 4, LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800;
constexpr DWORD MEM_COMMIT = 0x1000, MEM_IMAGE = 0x1000000, MEM_PRIVATE = 0x20000;
constexpr DWORD PAGE_READWRITE = 4, PAGE_GUARD = 0x100, PAGE_NOACCESS = 1;
constexpr DWORD EXCEPTION_ACCESS_VIOLATION = 0xc0000005, EXCEPTION_BREAKPOINT = 0x80000003;
constexpr DWORD CONTEXT_XSTATE = 0x100040;
constexpr LONG EXCEPTION_CONTINUE_SEARCH = 0;
constexpr DWORD ERROR_SUCCESS = 0, ERROR_WRITE_FAULT = 29, ERROR_INVALID_HANDLE = 6;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(std::intptr_t(-1))
struct IMAGE_DOS_HEADER { WORD e_magic = 0; };
struct CONTEXT { std::uintptr_t Rsp = 0, Esp = 0, Rip = 0, Eip = 0; DWORD ContextFlags = 0; };
struct EXCEPTION_RECORD {
    DWORD ExceptionCode = 0, ExceptionFlags = 0;
    EXCEPTION_RECORD* ExceptionRecord = nullptr;
    void* ExceptionAddress = nullptr;
    DWORD NumberParameters = 0;
    ULONG_PTR ExceptionInformation[15] {};
};
struct EXCEPTION_POINTERS { EXCEPTION_RECORD* ExceptionRecord; CONTEXT* ContextRecord; };
struct MEMORY_BASIC_INFORMATION { void* BaseAddress; void* AllocationBase; DWORD AllocationProtect; SIZE_T RegionSize; DWORD State, Protect, Type; };
using PVECTORED_EXCEPTION_HANDLER = LONG (WINAPI*)(EXCEPTION_POINTERS*);
using LPTHREAD_START_ROUTINE = DWORD (WINAPI*)(LPVOID);
HANDLE GetCurrentProcess();
DWORD GetCurrentProcessId();
DWORD GetCurrentThreadId();
DWORD GetLastError();
void SetLastError(DWORD);
BOOL GetModuleHandleExW(DWORD, LPCWSTR, HMODULE*);
DWORD GetModuleFileNameW(HMODULE, wchar_t*, DWORD);
DWORD GetTempPathW(DWORD, wchar_t*);
SIZE_T VirtualQuery(const void*, MEMORY_BASIC_INFORMATION*, SIZE_T);
HMODULE LoadLibraryExW(LPCWSTR, HANDLE, DWORD);
BOOL FreeLibrary(HMODULE);
FARPROC GetProcAddress(HMODULE, const char*);
PVOID AddVectoredExceptionHandler(ULONG, PVECTORED_EXCEPTION_HANDLER);
ULONG RemoveVectoredExceptionHandler(PVOID);
HANDLE CreateEventW(void*, BOOL, BOOL, LPCWSTR);
BOOL SetEvent(HANDLE);
DWORD WaitForSingleObject(HANDLE, DWORD);
HANDLE CreateThread(void*, SIZE_T, LPTHREAD_START_ROUTINE, void*, DWORD, DWORD*);
BOOL CloseHandle(HANDLE);
HANDLE CreateFileW(LPCWSTR, DWORD, DWORD, void*, DWORD, DWORD, HANDLE);
int _wfopen_s(FILE**, const wchar_t*, const wchar_t*);
inline long _InterlockedCompareExchange(volatile long* dst, long value, long expected) {
    std::atomic_ref<long> a(*const_cast<long*>(dst)); a.compare_exchange_strong(expected, value); return expected;
}
template<std::size_t N, class... A>
int _snwprintf_s(wchar_t (&dst)[N], std::size_t, const wchar_t* format, A... args) {
    return std::swprintf(dst, N, format, args...);
}
