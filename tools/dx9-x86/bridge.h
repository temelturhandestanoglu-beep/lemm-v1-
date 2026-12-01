#pragma once
// What the 32-bit proxies share: the 64-bit host (host.cpp, in the OptiScaler64 folder beside the proxy) they hand
// the game's frames to, the child window it presents into, the game's input held back while OptiScaler's menu is
// open, and the bridge that runs one host per game window. Each proxy brings its API as Bridge's Api (the device,
// its window and adapter, and the copy of the back buffer the host reads) and its names, defined before this is
// included: LogName (beside the host), Section (in OptiScaler.ini), SurfaceName (the child window's class and
// message) and PipePrefix.
#include <windows.h>
#define DIRECTINPUT_VERSION 0x0800
#include <dinput.h>
#include <dxgi1_2.h>
#include <psapi.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <bitset>
#include <chrono>
#include <concepts>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <mutex>
#include <string>
#include <vector>
#include "dx9_wire.h"
#include "dx9_exchange.h"
#include "source_pacing.h"
#include "../../OptiScaler/diagnostics/HostProgress.h"

using Microsoft::WRL::ComPtr;
using namespace dx9wire;
namespace HostProgress = Lemmylevni::Diagnostics::HostProgress;

namespace
{
HMODULE self = nullptr;
std::recursive_mutex lock;
std::filesystem::path hostFolder;
ProxyStatus status {};
thread_local uint64_t captureLimit = 0;
uint64_t CaptureWaitDeadline()
{
    const auto limit = Deadline(GpuWaitMs);
    return captureLimit ? (std::min)(limit, captureLimit) : limit;
}

std::atomic_bool menuOpen { false };

void Log(const char* format, ...)
{
    char line[1024] {};
    SYSTEMTIME t {};
    GetLocalTime(&t);
    int used = sprintf_s(line, "%02u:%02u:%02u.%03u ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list args;
    va_start(args, format);
    vsprintf_s(line + used, sizeof(line) - used, format, args);
    va_end(args);
    FILE* file = nullptr;
    if (_wfopen_s(&file, (hostFolder / LogName).c_str(), L"a") == 0 && file)
    {
        fprintf(file, "%s\n", line);
        fclose(file);
    }
}

// Each diagnostic site emits at most once per process; no per-frame disk logging.
#define KANE_DIAG(...) do { static std::atomic_bool seen{false}; \
    if (!seen.exchange(true, std::memory_order_relaxed)) Log("KANE-DIAG " __VA_ARGS__); } while (false)

// Filled by the current intercepted Present, then consumed only by that native call.
thread_local FrameKey nativePresentKey {};
template<class Call> auto TimedNativePresent(Call&& call)
{
    const FrameKey key = nativePresentKey;
    nativePresentKey = {};
    if (!key.session) return call();
    const auto start = std::chrono::steady_clock::now();
    const auto result = call();
    const DWORD error = GetLastError();
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now()-start).count();
    if (ms >= GameplaySoftMs || key.present % 600 == 0)
    {
        LARGE_INTEGER qpc {};
        QueryPerformanceCounter(&qpc);
        Log("native session=%llu generation=%llu renderFrameId=%llu presentId=%llu viewport=%u qpc=%lld presentMs=%.3f",
            key.session, key.generation, key.render, key.present, key.viewport, qpc.QuadPart, ms);
    }
    SetLastError(error);
    return result;
}

bool Replace(void** slot, void* replacement, void** original)
{
    DWORD old = 0;
    if (*slot == replacement || !VirtualProtect(slot, sizeof(void*), PAGE_EXECUTE_READWRITE, &old))
        return false;
    *original = InterlockedExchangePointer(reinterpret_cast<PVOID volatile*>(slot), replacement);
    VirtualProtect(slot, sizeof(void*), old, &old);
    return true;
}

// [Section] in OptiScaler.ini beside the host: true, false, 1 or 0; anything else is the default.
bool Setting(const wchar_t* key, bool fallback)
{
    wchar_t value[16] {};
    GetPrivateProfileStringW(Section, key, L"", value, 16, (hostFolder / L"OptiScaler.ini").c_str());
    if (!_wcsicmp(value, L"true") || !wcscmp(value, L"1"))
        return true;
    if (!_wcsicmp(value, L"false") || !wcscmp(value, L"0"))
        return false;
    return fallback;
}

// The host presents into a child window of the game's window, never into the game's window itself.
// A flip swap chain whose process ends without releasing it leaves its window unable to take another
// one (measured: E_ACCESSDENIED ten seconds after the presenting process was ended), and the game's
// own Present no longer shows there either. A lost host then only costs its child window: it is
// destroyed, the game's Present shows again, and the next host gets a new one. The child is made on
// the game window's thread, which pumps its messages; it takes no input (disabled, and transparent to
// hit testing), so the mouse and keys still reach the game's window. It is asked for and ended with
// posted messages: an engine that renders on its own thread may hold its window thread waiting for
// that very thread, so the Present never waits for the window thread.
const wchar_t* const surfaceClass = SurfaceName;
UINT surfaceRequest = 0;
// The child made for the next host, and the one a host presents into.
std::atomic<HWND> madeSurface { nullptr }, takenSurface { nullptr };
// The game's top-level windows (those of its device window and its focus window).
std::atomic<HWND> gameRoot { nullptr }, focusRoot { nullptr };

// Input the game must not see while OptiScaler's menu is open. The host reads the mouse and keys
// itself; the game's queued input messages, its key and cursor polls and its cursor clip are what is
// held back here.
POINT heldCursor {};
decltype(&GetCursorPos) realGetCursorPos = GetCursorPos;
decltype(&SetCursorPos) realSetCursorPos = SetCursorPos;
decltype(&GetAsyncKeyState) realGetAsyncKeyState = GetAsyncKeyState;
decltype(&GetKeyState) realGetKeyState = GetKeyState;
decltype(&GetKeyboardState) realGetKeyboardState = GetKeyboardState;
decltype(&ClipCursor) realClipCursor = ClipCursor;
decltype(&GetClipCursor) realGetClipCursor = GetClipCursor;
// The game's cursor clip while the menu is open (the menu needs the whole screen); put back when it
// closes. clipNone: the game had no clip, or asked for none.
std::mutex clipLock;
RECT gameClip {};
bool clipNone = true;
// Keys and mouse buttons (by virtual key) the game saw go down, from window messages and from raw
// input. Their release still reaches the game while the menu is open, so none stays held in the game.
std::bitset<256> gameDown, rawDown;
// Characters typed while the menu is open, passed to the host with the next frame for the menu's text
// fields.
std::mutex typedLock;
std::wstring typed;

bool HeldInput(UINT message)
{
    return (message >= WM_MOUSEFIRST && message <= WM_MOUSELAST) || message == WM_INPUT || message == WM_KEYDOWN ||
           message == WM_KEYUP || message == WM_CHAR || message == WM_DEADCHAR || message == WM_UNICHAR;
}
LRESULT CALLBACK SurfaceProc(HWND window, UINT message, WPARAM w, LPARAM l)
{
    return message == WM_NCHITTEST ? HTTRANSPARENT : DefWindowProcW(window, message, w, l);
}
HWND MakeSurface(HWND parent)
{
    static const ATOM type = []
    {
        WNDCLASSW kind {};
        kind.lpfnWndProc = SurfaceProc;
        kind.hInstance = self;
        kind.lpszClassName = surfaceClass;
        return RegisterClassW(&kind);
    }();
    RECT client {};
    GetClientRect(parent, &client);
    return CreateWindowExW(WS_EX_NOPARENTNOTIFY, MAKEINTATOM(type), L"",
                           WS_CHILD | WS_VISIBLE | WS_DISABLED | WS_CLIPSIBLINGS, 0, 0, client.right, client.bottom,
                           parent, nullptr, self, nullptr);
}

// Fullscreen the host can be seen in. An exclusive fullscreen swap chain owns the display and the host's swap chain on
// its window would never show, so a game that asks for fullscreen stays windowed and its window becomes a borderless
// one over its monitor: it looks like fullscreen, and the game is told it is. Done on the window's own thread, which
// takes the request from its queue (Filter), for the reason the child window is: the Present never waits for it.
UINT restyleRequest = 0;
struct Restyled
{
    HWND window = nullptr;
    LONG_PTR style = 0, exStyle = 0;
    RECT rect {};
} restyled;
void RestyleNow(HWND window, bool borderless)
{
    if (borderless)
    {
        if (restyled.window != window)
        {
            restyled = { window, GetWindowLongPtrW(window, GWL_STYLE), GetWindowLongPtrW(window, GWL_EXSTYLE) };
            GetWindowRect(window, &restyled.rect);
        }
        MONITORINFO monitor { sizeof(monitor) };
        GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &monitor);
        const RECT& r = monitor.rcMonitor;
        SetWindowLongPtrW(window, GWL_STYLE, (restyled.style & ~WS_OVERLAPPEDWINDOW) | WS_POPUP | WS_VISIBLE);
        SetWindowLongPtrW(window, GWL_EXSTYLE,
                          restyled.exStyle &
                              ~(WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE));
        SetWindowPos(window, HWND_TOP, r.left, r.top, r.right - r.left, r.bottom - r.top,
                     SWP_FRAMECHANGED | SWP_SHOWWINDOW);
        Log("window %p is borderless over its monitor (%ldx%ld) for the fullscreen the game asked for", window,
            r.right - r.left, r.bottom - r.top);
    }
    else if (restyled.window == window)
    {
        SetWindowLongPtrW(window, GWL_STYLE, restyled.style);
        SetWindowLongPtrW(window, GWL_EXSTYLE, restyled.exStyle);
        const RECT& r = restyled.rect;
        SetWindowPos(window, nullptr, r.left, r.top, r.right - r.left, r.bottom - r.top,
                     SWP_FRAMECHANGED | SWP_NOZORDER | SWP_NOACTIVATE);
        restyled = {};
        Log("window %p is back to its own style for windowed mode", window);
    }
}

// The virtual key of a key or mouse button message, and whether it presses or releases it; 0 for other
// messages.
int MessageKey(const MSG& msg, bool& down)
{
    down = false;
    switch (msg.message)
    {
    case WM_KEYDOWN:
        down = true;
        [[fallthrough]];
    case WM_KEYUP:
        return static_cast<int>(msg.wParam & 0xFF);
    case WM_LBUTTONDOWN:
    case WM_LBUTTONDBLCLK:
        down = true;
        [[fallthrough]];
    case WM_LBUTTONUP:
        return VK_LBUTTON;
    case WM_RBUTTONDOWN:
    case WM_RBUTTONDBLCLK:
        down = true;
        [[fallthrough]];
    case WM_RBUTTONUP:
        return VK_RBUTTON;
    case WM_MBUTTONDOWN:
    case WM_MBUTTONDBLCLK:
        down = true;
        [[fallthrough]];
    case WM_MBUTTONUP:
        return VK_MBUTTON;
    case WM_XBUTTONDOWN:
    case WM_XBUTTONDBLCLK:
        down = true;
        [[fallthrough]];
    case WM_XBUTTONUP:
        return GET_XBUTTON_WPARAM(msg.wParam) == XBUTTON1 ? VK_XBUTTON1 : VK_XBUTTON2;
    }
    return 0;
}

// Follows the keys and buttons a raw input packet presses and releases; true when it releases one the
// game saw go down.
bool RawRelease(LPARAM handle, bool menu)
{
    RAWINPUT data {};
    UINT size = sizeof(data);
    if (GetRawInputData(reinterpret_cast<HRAWINPUT>(handle), RID_INPUT, &data, &size, sizeof(RAWINPUTHEADER)) ==
        UINT(-1))
        return false;
    bool owed = false;
    const auto follow = [&](UINT vk, bool down, bool up)
    {
        if (up && rawDown[vk])
        {
            rawDown[vk] = false;
            owed = true;
        }
        else if (down && !menu)
            rawDown[vk] = true;
    };
    if (data.header.dwType == RIM_TYPEKEYBOARD && data.data.keyboard.VKey < 256)
    {
        const bool up = (data.data.keyboard.Flags & RI_KEY_BREAK) != 0;
        follow(data.data.keyboard.VKey, !up, up);
    }
    else if (data.header.dwType == RIM_TYPEMOUSE)
    {
        // RI_MOUSE_LEFT_BUTTON_DOWN and _UP, then right, middle, button 4 and button 5, two bits each.
        const UINT buttons[] { VK_LBUTTON, VK_RBUTTON, VK_MBUTTON, VK_XBUTTON1, VK_XBUTTON2 };
        const USHORT flags = data.data.mouse.usButtonFlags;
        for (UINT b = 0; b < 5; ++b)
            follow(buttons[b], (flags & (1u << (2 * b))) != 0, (flags & (2u << (2 * b))) != 0);
    }
    return owed;
}

void Consume(MSG& msg)
{
    msg.message = WM_NULL;
    msg.wParam = 0;
    msg.lParam = 0;
}

// Every message the game window's thread takes from its queue passes here first: the child window
// requests, and the game's input while the menu is open. A message hook sees them whatever window
// procedures the game or an overlay install later.
void Filter(MSG& msg)
{
    if (msg.message == surfaceRequest && surfaceRequest)
    {
        // One child per game window: a request that arrives late, after a child was made or taken for
        // this window, makes none.
        const auto ours = [&](HWND child) { return child && IsWindow(child) && GetParent(child) == msg.hwnd; };
        if (msg.wParam)
        {
            if (!ours(madeSurface) && !ours(takenSurface))
                if (const HWND unused = madeSurface.exchange(MakeSurface(msg.hwnd)))
                    DestroyWindow(unused);
        }
        else if (IsWindow(reinterpret_cast<HWND>(msg.lParam)))
            DestroyWindow(reinterpret_cast<HWND>(msg.lParam));
        Consume(msg);
        return;
    }
    if (msg.message == restyleRequest && restyleRequest)
    {
        RestyleNow(msg.hwnd, msg.wParam != 0);
        Consume(msg);
        return;
    }
    if (!HeldInput(msg.message))
        return;
    // Raw input is the game's whichever of its windows it is registered to.
    const HWND root = msg.hwnd ? GetAncestor(msg.hwnd, GA_ROOT) : nullptr;
    if (msg.message != WM_INPUT && (!root || (root != gameRoot && root != focusRoot)))
        return;
    const bool menu = menuOpen;
    bool down = false, owed = false;
    if (const int vk = MessageKey(msg, down); vk && down && !menu)
        gameDown[vk] = true;
    else if (vk && !down && gameDown[vk])
    {
        gameDown[vk] = false;
        owed = true;
    }
    if (msg.message == WM_INPUT)
        owed = RawRelease(msg.lParam, menu);
    if (!menu || owed)
        return;
    if (msg.message == WM_CHAR || msg.message == WM_UNICHAR)
    {
        std::lock_guard guard(typedLock);
        if (msg.wParam >= 0x20 && msg.wParam < 0xFFFF && typed.size() < 256)
            typed.push_back(static_cast<wchar_t>(msg.wParam));
    }
    // The characters of a held key, for the menu (the game's own TranslateMessage gets WM_NULL).
    else if (msg.message == WM_KEYDOWN)
        TranslateMessage(&msg);
    // The clean-up the game's handling of WM_INPUT would have done.
    else if (msg.message == WM_INPUT && GET_RAWINPUT_CODE_WPARAM(msg.wParam) == RIM_INPUT)
        DefWindowProcW(msg.hwnd, msg.message, msg.wParam, msg.lParam);
    ++status.blockedInput;
    Consume(msg);
}
LRESULT CALLBACK MessageHook(int code, WPARAM removal, LPARAM l)
{
    if (code == HC_ACTION && (removal & PM_REMOVE) && l)
        Filter(*reinterpret_cast<MSG*>(l));
    return CallNextHookEx(nullptr, code, removal, l);
}

BOOL WINAPI HeldGetCursorPos(LPPOINT point)
{
    if (menuOpen && point)
    {
        *point = heldCursor;
        return TRUE;
    }
    return realGetCursorPos(point);
}
BOOL WINAPI HeldSetCursorPos(int x, int y) { return menuOpen ? TRUE : realSetCursorPos(x, y); }
// Keys polled while the menu is open read as up, as OptiScaler's own hold does in a game it runs in.
SHORT WINAPI HeldGetAsyncKeyState(int vk) { return menuOpen ? 0 : realGetAsyncKeyState(vk); }
SHORT WINAPI HeldGetKeyState(int vk) { return menuOpen ? 0 : realGetKeyState(vk); }
BOOL WINAPI HeldGetKeyboardState(PBYTE keys)
{
    const BOOL result = realGetKeyboardState(keys);
    if (result && keys && menuOpen)
        std::memset(keys, 0, 256);
    return result;
}
BOOL WINAPI HeldClipCursor(const RECT* rect)
{
    {
        std::lock_guard guard(clipLock);
        if (menuOpen)
        {
            clipNone = !rect;
            if (rect)
                gameClip = *rect;
            return TRUE;
        }
    }
    return realClipCursor(rect);
}
RECT VirtualScreen()
{
    const int x = GetSystemMetrics(SM_XVIRTUALSCREEN), y = GetSystemMetrics(SM_YVIRTUALSCREEN);
    return { x, y, x + GetSystemMetrics(SM_CXVIRTUALSCREEN), y + GetSystemMetrics(SM_CYVIRTUALSCREEN) };
}
BOOL WINAPI HeldGetClipCursor(LPRECT rect)
{
    {
        std::lock_guard guard(clipLock);
        if (menuOpen && rect)
        {
            *rect = clipNone ? VirtualScreen() : gameClip;
            return TRUE;
        }
    }
    return realGetClipCursor(rect);
}

void PatchImports(HMODULE module)
{
    auto base = reinterpret_cast<BYTE*>(module);
    auto dos = reinterpret_cast<IMAGE_DOS_HEADER*>(base);
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS*>(base + dos->e_lfanew);
    const auto& directory = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!directory.VirtualAddress)
        return;
    const auto pair = [](auto real, auto replacement)
    { return std::pair { reinterpret_cast<void*>(real), reinterpret_cast<void*>(replacement) }; };
    const std::pair<void*, void*> held[] {
        pair(realGetCursorPos, HeldGetCursorPos),         pair(realSetCursorPos, HeldSetCursorPos),
        pair(realGetAsyncKeyState, HeldGetAsyncKeyState), pair(realGetKeyState, HeldGetKeyState),
        pair(realGetKeyboardState, HeldGetKeyboardState), pair(realClipCursor, HeldClipCursor),
        pair(realGetClipCursor, HeldGetClipCursor),
    };
    for (auto entry = reinterpret_cast<IMAGE_IMPORT_DESCRIPTOR*>(base + directory.VirtualAddress); entry->Name; ++entry)
    {
        if (_stricmp(reinterpret_cast<char*>(base + entry->Name), "user32.dll") != 0)
            continue;
        for (auto thunk = reinterpret_cast<IMAGE_THUNK_DATA*>(base + entry->FirstThunk); thunk->u1.Function; ++thunk)
            for (const auto& [real, replacement] : held)
            {
                void* original = nullptr;
                if (thunk->u1.Function == reinterpret_cast<uintptr_t>(real))
                    Replace(reinterpret_cast<void**>(&thunk->u1.Function), replacement, &original);
            }
    }
}
// DirectInput 8 (Just Cause 2 reads the mouse there): while the menu is open a device's state reads as nothing
// pressed and nothing moved, and its buffered data keeps only releases, so no key or button stays held in the game.
// The ANSI and wide devices have tables of their own; every device of a kind shares one.
using DeviceState = HRESULT(STDMETHODCALLTYPE*)(IDirectInputDevice8W*, DWORD, LPVOID);
using DeviceData = HRESULT(STDMETHODCALLTYPE*)(IDirectInputDevice8W*, DWORD, LPDIDEVICEOBJECTDATA, LPDWORD, DWORD);
DeviceState realDeviceState[2] {};
DeviceData realDeviceData[2] {};
template <int Kind> HRESULT STDMETHODCALLTYPE HeldDeviceState(IDirectInputDevice8W* device, DWORD size, LPVOID data)
{
    const HRESULT result = realDeviceState[Kind](device, size, data);
    if (menuOpen && SUCCEEDED(result) && data)
        std::memset(data, 0, size);
    return result;
}
template <int Kind>
HRESULT STDMETHODCALLTYPE HeldDeviceData(IDirectInputDevice8W* device, DWORD stride, LPDIDEVICEOBJECTDATA items,
                                         LPDWORD count, DWORD flags)
{
    const HRESULT result = realDeviceData[Kind](device, stride, items, count, flags);
    if (!menuOpen || FAILED(result) || !items || !count || (flags & DIGDD_PEEK) || stride < sizeof(DIDEVICEOBJECTDATA))
        return result;
    DIDEVCAPS caps { sizeof(caps) };
    const bool mouse =
        SUCCEEDED(device->GetCapabilities(&caps)) && GET_DIDEVICE_TYPE(caps.dwDevType) == DI8DEVTYPE_MOUSE;
    auto at = [&](DWORD i)
    { return reinterpret_cast<DIDEVICEOBJECTDATA*>(reinterpret_cast<BYTE*>(items) + i * stride); };
    DWORD kept = 0;
    for (DWORD i = 0; i < *count; ++i)
    {
        const DIDEVICEOBJECTDATA* item = at(i);
        const bool button = !mouse || (item->dwOfs >= DIMOFS_BUTTON0 && item->dwOfs <= DIMOFS_BUTTON7);
        if (button && !(item->dwData & 0x80))
            std::memmove(at(kept++), item, stride);
    }
    *count = kept;
    return result;
}
template <int Kind> void HookDirectInput(REFIID api)
{
    using Create = HRESULT(WINAPI*)(HINSTANCE, DWORD, REFIID, LPVOID*, LPUNKNOWN);
    const HMODULE dinput = GetModuleHandleW(L"dinput8.dll");
    const auto create = dinput ? reinterpret_cast<Create>(GetProcAddress(dinput, "DirectInput8Create")) : nullptr;
    ComPtr<IDirectInput8W> input;
    ComPtr<IDirectInputDevice8W> device;
    if (realDeviceState[Kind] || !create ||
        FAILED(create(GetModuleHandleW(nullptr), DIRECTINPUT_VERSION, api,
                      reinterpret_cast<void**>(input.GetAddressOf()), nullptr)) ||
        FAILED(input->CreateDevice(GUID_SysMouse, &device, nullptr)))
        return;
    auto table = *reinterpret_cast<void***>(device.Get());
    Replace(&table[9], reinterpret_cast<void*>(HeldDeviceState<Kind>),
            reinterpret_cast<void**>(&realDeviceState[Kind]));
    Replace(&table[10], reinterpret_cast<void*>(HeldDeviceData<Kind>), reinterpret_cast<void**>(&realDeviceData[Kind]));
    Log("DirectInput %s devices hooked: the menu holds them", Kind ? "wide" : "ANSI");
}

// Every module loaded so far: run at each host start and each time the menu opens, so modules the
// game loads later are covered too.
void PatchInputCalls()
{
    HMODULE modules[1024] {};
    DWORD bytes = 0;
    if (K32EnumProcessModules(GetCurrentProcess(), modules, sizeof(modules), &bytes))
        for (DWORD i = 0; i < bytes / sizeof(HMODULE) && i < 1024; ++i)
            if (modules[i] != self)
                PatchImports(modules[i]);
    HookDirectInput<0>(IID_IDirectInput8A);
    HookDirectInput<1>(IID_IDirectInput8W);
}

// OptiScaler's menu opened or closed in the host. While it is open the cursor the game reads stays
// where it was and the game's cursor clip is lifted; on closing, the clip the game had, or asked for
// meanwhile, is put back.
void MenuChanged(bool open)
{
    if (open == menuOpen)
        return;
    if (open)
    {
        PatchInputCalls();
        realGetCursorPos(&heldCursor);
    }
    std::lock_guard guard(clipLock);
    if (open)
    {
        const RECT screen = VirtualScreen();
        clipNone = !realGetClipCursor(&gameClip) || EqualRect(&gameClip, &screen);
    }
    menuOpen = open;
    realClipCursor(open || clipNone ? nullptr : &gameClip);
}

// The message hook on the threads of the game's device and focus windows (once per thread), and the
// cursor calls.
void HookGame(HWND window, HWND focus)
{
    static std::vector<DWORD> hooked;
    if (!surfaceRequest)
        surfaceRequest = RegisterWindowMessageW(SurfaceName);
    if (!restyleRequest)
        restyleRequest = RegisterWindowMessageW((std::wstring(SurfaceName) + L"Restyle").c_str());
    gameRoot = GetAncestor(window, GA_ROOT);
    focusRoot = GetAncestor(focus, GA_ROOT);
    for (const HWND target : { window, focus })
    {
        const DWORD thread = GetWindowThreadProcessId(target, nullptr);
        if (!thread || std::find(hooked.begin(), hooked.end(), thread) != hooked.end())
            continue;
        if (SetWindowsHookExW(WH_GETMESSAGE, MessageHook, self, thread))
        {
            hooked.push_back(thread);
            Log("messages of thread %lu hooked: the menu holds the game's input there", thread);
        }
        else
            Log("cannot hook the messages of thread %lu (%lu)", thread, GetLastError());
    }
    PatchInputCalls();
}

// The fullscreen the game asked for, or windowed again: the window's thread restyles it (RestyleNow). borderlessFor is
// the window last asked to be borderless, so a game that asks every frame posts once.
HWND borderlessFor = nullptr;
void Restyle(HWND window, HWND focus, bool borderless)
{
    if (!window || borderless == (borderlessFor == window))
        return;
    HookGame(window, focus ? focus : window);
    borderlessFor = borderless ? window : nullptr;
    PostMessageW(window, restyleRequest, borderless, 0);
}

struct Host
{
    Handle pipe, process, job;
    HostProgress::Mapping progress;
    std::wstring progressName;
    DWORD processId = 0;
    // What the host answered its Hello with beyond Version 2 (dx9_wire.h, HostDepth).
    uint32_t capabilities = 0;
    uint64_t session = 0;
    // An ended host and its job, until it has left: the next host waits for it (Retire).
    Handle retired, retiredJob;

    // Closing the pipe asks the host to release its swap chain and leave.
    void Stop()
    {
        pipe.reset();
        if (process)
        {
            retired.reset(process.value);
            retiredJob.reset(job.value);
            process.value = job.value = nullptr;
        }
    }
    // A host that has not left within five seconds is ended.
    void Retire()
    {
        if (retired && WaitForSingleObject(retired.value, 5000) == WAIT_TIMEOUT)
            TerminateProcess(retired.value, 7);
        retired.reset();
        retiredJob.reset();
    }
    // Terminate only the isolated helper, without waiting on its SDK destructor.
    // Keep its process/job handles as the retirement proof for shared resources.
    void Quarantine()
    {
        Stop();
        if (retired && WaitForSingleObject(retired.value, 0) != WAIT_OBJECT_0)
            TerminateProcess(retired.value, ERROR_TIMEOUT);
    }
    bool QuarantineExited() const
    {
        return !retired || WaitForSingleObject(retired.value, 0) == WAIT_OBJECT_0;
    }

    bool Start(const LUID& luid, HWND window)
    {
        const auto exe = hostFolder / L"OptiScalerDx9Host.exe";
        KANE_DIAG("host start: %ls", exe.c_str());
        LARGE_INTEGER ticks {};
        QueryPerformanceCounter(&ticks);
        static std::atomic<uint64_t> sessions {0};
        session = (static_cast<uint64_t>(ticks.QuadPart) << 16) ^
                  (static_cast<uint64_t>(GetCurrentProcessId()) << 32) ^ ++sessions;
        if (!session) session = ++sessions;
        progressName = L"Local\\Lemmylevni.HostProgress." + std::to_wstring(GetCurrentProcessId()) +
                       L"." + std::to_wstring(session);
        processId = 0;
        if (!progress.Create(progressName.c_str(), GetCurrentProcessId(), session))
        {
            progressName.clear();
            Log("HF2 host progress mapping unavailable; bridge behavior unchanged");
        }
        const auto name =
            std::wstring(PipePrefix) + std::to_wstring(GetCurrentProcessId()) + L"-" + std::to_wstring(ticks.QuadPart);
        pipe.reset(CreateNamedPipeW(
            name.c_str(), PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED | FILE_FLAG_FIRST_PIPE_INSTANCE,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, 1, 4096, 4096, 0, nullptr));
        Handle connected(CreateEventW(nullptr, TRUE, FALSE, nullptr));
        if (!pipe || !connected)
            return false;
        OVERLAPPED overlap {};
        overlap.hEvent = connected.value;
        const bool pending = !ConnectNamedPipe(pipe.value, &overlap) && GetLastError() == ERROR_IO_PENDING;
        auto cancel = [&]
        {
            if (pending)
            {
                DWORD n = 0;
                CancelIoEx(pipe.value, &overlap);
                GetOverlappedResult(pipe.value, &overlap, &n, TRUE);
            }
            return false;
        };
        // The host dies with the game: the job closes with this process.
        job.reset(CreateJobObjectW(nullptr, nullptr));
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits {};
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        if (!job || !SetInformationJobObject(job.value, JobObjectExtendedLimitInformation, &limits, sizeof(limits)))
            return cancel();
        auto command = L"\"" + exe.wstring() + L"\" \"" + name + L"\" " + std::to_wstring(GetCurrentProcessId());
        if (!progressName.empty()) command += L" \"" + progressName + L"\"";
        STARTUPINFOW startup { sizeof(startup) };
        PROCESS_INFORMATION info {};
        if (!CreateProcessW(exe.c_str(), command.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW | CREATE_SUSPENDED,
                            nullptr, hostFolder.c_str(), &startup, &info))
        {
            Log("cannot start %ls (%lu)", exe.c_str(), GetLastError());
            return cancel();
        }
        KANE_DIAG("host process created pid=%lu", info.dwProcessId);
        process.reset(info.hProcess);
        processId = info.dwProcessId;
        progress.SetHost(processId); // initialized before the suspended child can open the mapping
        Handle thread(info.hThread);
        if (!AssignProcessToJobObject(job.value, process.value) || ResumeThread(thread.value) == DWORD(-1))
        {
            TerminateProcess(process.value, 1);
            return cancel();
        }
        if (pending)
        {
            HANDLE waits[] { connected.value, process.value };
            DWORD n = 0;
            if (WaitForMultipleObjects(2, waits, FALSE, StartupTimeoutMs) != WAIT_OBJECT_0 ||
                !GetOverlappedResult(pipe.value, &overlap, &n, FALSE))
                return cancel();
        }
        ULONG client = 0;
        if (!GetNamedPipeClientProcessId(pipe.value, &client) || client != info.dwProcessId)
            return false;
        dx9wire::Hello hello;
        hello.pid = GetCurrentProcessId();
        hello.window = static_cast<uint32_t>(reinterpret_cast<uintptr_t>(window));
        hello.luidLow = luid.LowPart;
        hello.luidHigh = luid.HighPart;
        Ack ack;
        capabilities = 0;
        if (!Request(pipe.value, process.value, Kind::Hello, &hello, sizeof(hello), ack, StartupTimeoutMs) ||
            ack.result != Result::Ready)
            return false;
        capabilities = ack.reserved;
        // An old host remains compatible with old V2 proxies, but cannot prove
        // the new client's session/frame contract. Keep this client native.
        if (!(capabilities & HostLifecycleFrame)) return false;
        const dx9wire::Session identity {session};
        if (!Request(pipe.value, process.value, Kind::LifecycleSession, &identity, sizeof(identity), ack, StartupTimeoutMs) ||
            ack.result != Result::Ready || ack.generation != session)
            return false;
        return true;
    }
};

// A stage that can hand the game's scene depth to the host (the DXGI proxy's, for D3D11): what it offers after a
// build, the host's answer, and whether this frame carries it.
template <class Stage>
concept DepthStage = requires(Stage& stage, dx9wire::Depth& depth) {
    { stage.DepthBuild(depth) } -> std::same_as<bool>;
    stage.DepthAnswered(true);
    { stage.DepthFrame() } -> std::same_as<bool>;
};

template <class Stage>
concept GameFenceStage = requires(Stage& stage, dx9wire::GameFence& fence, HANDLE process, uint64_t handle) {
    { stage.FenceBuild(fence, process) } -> std::same_as<bool>;
    stage.FenceReclaim(process, handle);
    stage.FenceAnswered(true);
    { stage.FenceFrame() } -> std::same_as<bool>;
    { stage.FenceValue() } -> std::same_as<uint64_t>;
};

template <class Api> struct Bridge
{
    using Device = typename Api::Device;
    using Back = typename Api::Back;
    Host host;
    typename Api::Stage stage;
    Device* device = nullptr;
    HWND window = nullptr;
    // The interval each device asked for, which the host presents at (a forced window may have made it
    // one in the game's API).
    std::vector<std::pair<Device*, UINT>> intervals;
    uint64_t generation = 0, frame = 0;
    bool built = false, disabled = false, pipelined = true;
    SourcePacing sourcePacing;
    using Clock = std::chrono::steady_clock;
    Clock::time_point pendingPosted {};
    bool pendingWaitCurrent = false, pacingReported = false, pacingReportedRunning = false;
    ULONGLONG pacingReportedAt = 0;
    unsigned ackSamples = 0, currentWaitSamples = 0;
    double ackWaitSumMs = 0, ackWaitMaxMs = 0, ackAgeSumMs = 0, ackAgeMaxMs = 0;
    // A frame posted to the host whose answer is collected at the next Present (or before anything
    // else uses the pipe), so the game renders its next frame while the host presents this one.
    uint64_t pending = 0;
    uint64_t pendingDeadline = 0;
    uint64_t pendingStartedAt = 0;
    Exchange exchange;
    bool exchangeSoftReported = false;
    uint64_t presentAttempt = 0;
    uint64_t warmupLastPresent = StartupFrameCount;
    std::array<uint64_t, MaxLateRequests + 1> lateFrames {};
    size_t lateCount = 0;
    bool childHidden = false, dropRequested = false;
    bool frameAcknowledged = false;
    bool localIpcSkipped = false, stageSetupPending = false, fenceSetupPending = false;
    // All gameplay IPC within a Present (including resize Drop/Build/Depth)
    // shares this deadline; no control packet can renew a 200 ms budget.
    uint64_t activeIpcDeadline = 0;
    // An unacknowledged shared input is never reusable. The bridge stays native
    // for this game process; storage retires only after the helper has exited.
    bool quarantined = false;
    // The host starts on its own thread while the game presents natively, then takes the window.
    enum class Link
    {
        Down,
        Starting,
        Up
    } link = Link::Down;
    Handle starter;
    LUID startLuid {};
    HWND focus = nullptr;
    // This host's child window, and when one was last asked of the game window's thread.
    HWND surface = nullptr;
    bool surfaceAsked = false;
    ULONGLONG surfaceAskedAt = 0;
    // When the game last presented to the host's window, whether its device was lost then, and when a
    // host was last replaced for a new window.
    ULONGLONG windowPresentedAt = 0, restartedAt = 0;
    bool lost = false;
    // Last ACK deferred visible presentation; proxies return their busy/failure
    // result while retaining the healthy host, settings and shared stage.
    bool deferred = false;
    // Failures in a row. A host that presented 600 frames before it failed starts the count again, so
    // only a host that keeps failing early leaves the session native.
    uint32_t strikes = 0;
    uint64_t sinceStart = 0;
    ULONGLONG retryAt = 0;

    // Ends the link: closing the pipe asks the host to leave, and its child window is destroyed.
    void Down()
    {
        host.Stop();
        takenSurface = nullptr;
        if (surface && IsWindow(surface))
            PostMessageW(GetAncestor(surface, GA_PARENT), surfaceRequest, 0, LPARAM(surface));
        surface = nullptr;
        childHidden = false;
        surfaceAsked = false;
        link = Link::Down;
        built = false;
        pending = 0;
        sourcePacing.Reset();
        pacingReported = false;
        ackSamples = currentWaitSamples = 0;
        ackWaitSumMs = ackWaitMaxMs = ackAgeSumMs = ackAgeMaxMs = 0;
        status.state = 0;
        MenuChanged(false);
    }

    void Fault(const char* why, bool retryNow = false)
    {
        Log("host lost (%s); this frame is presented natively", why);
        if (pending || built || stage.Made())
        {
            quarantined = disabled = true;
            status.disabled = 1;
            if constexpr (requires { stage.Quarantine(); }) stage.Quarantine();
            host.Quarantine();
            Log("shared frame quarantined; host termination requested, native output remains active until restart");
        }
        Down();
        ++status.faults;
        strikes = sinceStart >= 600 ? 1 : strikes + 1;
        sinceStart = 0;
        if (strikes > 3)
        {
            disabled = true;
            status.disabled = 1;
            Log("host failed %u times in a row; the game presents natively for the rest of the session", strikes);
        }
        retryAt = GetTickCount64() + (retryNow ? 0 : 1000ull * strikes);
    }

    // The game presents to a new window: a new host for it, straight away. Not a failure, unless the
    // game moved within 10 s of the last move, so a game that keeps moving between windows cannot start
    // hosts without end.
    void Restart(const char* why)
    {
        const ULONGLONG tick = GetTickCount64();
        const bool again = restartedAt && tick - restartedAt < 10000;
        restartedAt = tick;
        if (again)
        {
            Fault(why);
            return;
        }
        Log("host %u ended: %s; a new host starts", status.hostStarts, why);
        Down();
        retryAt = 0;
    }

    void SetInterval(Device* game, UINT interval)
    {
        const auto known = std::find_if(intervals.begin(), intervals.end(), [&](auto& i) { return i.first == game; });
        if (known != intervals.end())
            known->second = interval;
        else
            intervals.push_back({ game, interval });
    }
    UINT Interval(Device* game)
    {
        const auto known = std::find_if(intervals.begin(), intervals.end(), [&](auto& i) { return i.first == game; });
        return known != intervals.end() ? known->second : 1;
    }

    DWORD FrameAnswerBudgetMs() const
    {
        return presentAttempt <= warmupLastPresent ? StartupFrameAnswerTimeoutMs : GameplayAnswerTimeoutMs;
    }

    uint64_t FrameDeadline() const
    {
        const auto budget = FrameAnswerBudgetMs();
        // Warmup extends only the frame answer, from this Present's existing
        // start. Build/Depth keep their original startup/control deadlines.
        return activeIpcDeadline ? activeIpcDeadline + (budget - GameplayAnswerTimeoutMs) : Deadline(budget);
    }

    uint64_t IpcDeadline() const
    {
        return activeIpcDeadline ? activeIpcDeadline :
            Deadline(frameAcknowledged ? GameplayAnswerTimeoutMs : AnswerTimeoutMs);
    }

    uint64_t SoftLimit(uint64_t hard) const
    {
        return frameAcknowledged ? hard - (GameplayAnswerTimeoutMs - GameplaySoftMs) : hard;
    }

    void NativeSurface(bool hide)
    {
        if (childHidden != hide)
        {
            if (hide) MenuChanged(false);
            if (surface) ShowWindowAsync(surface, hide ? SW_HIDE : SW_SHOWNOACTIVATE);
        }
        childHidden = hide;
    }

    // Returns only when the worker has a receipt. A soft miss keeps its full
    // packet, transfer progress, generation and shared handles in flight.
    bool RetireNotIssued()
    {
        LifecycleFrame request;
        if (!exchange.NotIssuedRequest(request) || exchange.kind != Kind::LifecycleFrame || !pending ||
            request.frame.id != pending || request.frame.generation != generation ||
            request.key.generation != generation || request.key.session != host.session)
            return false;
        // No WriteFile was attempted, so neither the frame nor its text reached
        // the host. Restore older text ahead of input collected in the meantime.
        const uint32_t textCount = request.frame.textCount; // packed field: copy, never bind a reference
        const auto count = (std::min)(textCount, static_cast<uint32_t>(std::size(request.frame.text)));
        if (count)
        {
            std::lock_guard guard(typedLock);
            typed.insert(0, request.frame.text, count);
            status.typed -= (std::min)(status.typed, static_cast<decltype(status.typed)>(count));
        }
        pending = 0;
        localIpcSkipped = true;
        NativeSurface(true);
        return true; // not an ACK; frameAcknowledged and presentation counters stay unchanged
    }

    void ReportExchange(const char* boundary)
    {
        const auto request = exchange.PendingDiagnostic();
        Exchange::Diagnostic report;
        const bool terminal = exchange.CompletedDiagnostic(report);
        const bool attempted = exchange.WriteAttempted();
        const auto* shared = host.progress.View();
        HostProgress::Snapshot phase;
        const bool owner = HostProgress::Valid(shared, GetCurrentProcessId(), host.processId, host.session);
        const bool coherent = owner && HostProgress::Read(*shared, phase);
        const auto now = GetTickCount64();
        // Capture before any disk write: logging must not move the phase/time
        // observation forward, or turn a later phase into an earlier timestamp.
        const bool localHard = !terminal && attempted && request.retirementDeadline && now >= request.retirementDeadline;
        Log("HF2-IPC boundary=%s session=%llu generation=%llu frame=%llu kind=%u terminal=%u "
            "budgetStart=%llu requestStart=%llu workerStart=%llu soft=%llu hard=%llu retire=%llu observed=%llu "
            "writeAttempted=%u localHardExpired=%u",
            boundary, host.session, generation, pending, unsigned(request.kind), unsigned(terminal),
            request.budgetStartedAt, request.requestStartedAt, terminal ? report.workerStartedAt : 0ull,
            request.softDeadline, request.hardDeadline, request.retirementDeadline, now, unsigned(attempted), unsigned(localHard));
        if (terminal)
        {
            const char* stage = report.stage == Exchange::Stage::Post ? "post" :
                report.stage == Exchange::Stage::Read ? "read" :
                report.stage == Exchange::Stage::Validation ? "ack-validation" : "none";
            Log("HF2-IPC terminalStage=%s win32=%lu transferPoint=%u transferError=%lu waitResult=%lu "
                "transferred=%u issued=%u sent=%u ackRead=%u ackMismatch=0x%08X ackCompleted=%llu "
                "received=%llu finished=%llu noWireRetired=%u peerObserved=%u peerWait=%lu peerWaitError=%lu "
                "peerExitKnown=%u peerExit=0x%08lX peerQueryError=%lu terminateAttempted=%u terminateSucceeded=%u terminateError=%lu",
                stage, static_cast<unsigned long>(report.win32Error), unsigned(report.transfer.point),
                static_cast<unsigned long>(report.transfer.error), static_cast<unsigned long>(report.transfer.waitResult),
                report.transfer.transferred, unsigned(report.issued), unsigned(report.sent), unsigned(report.ackRead),
                report.ackMismatch, report.ackCompletedAt, report.receivedAt, report.finishedAt,
                unsigned(report.notIssued), unsigned(report.peerObserved), static_cast<unsigned long>(report.peerWait),
                static_cast<unsigned long>(report.peerWaitError), unsigned(report.peerExitKnown),
                static_cast<unsigned long>(report.peerExitCode), static_cast<unsigned long>(report.peerQueryError),
                unsigned(report.terminateAttempted), unsigned(report.terminateSucceeded),
                static_cast<unsigned long>(report.terminateError));
        }
        if (!coherent)
        {
            Log("HF2-PHASE ownerValid=%u coherent=0; no phase attribution", unsigned(owner));
            return;
        }
        const bool matches = phase.session == host.session && phase.generation == generation && phase.frame == pending;
        Log("HF2-PHASE ownerValid=1 coherent=1 matchesPending=%u session=%llu generation=%llu frame=%llu "
            "render=%llu present=%llu viewport=%u thread=%u phase=%s entered=%llu phaseAgeMs=%llu "
            "frameStarted=%llu frameAgeMs=%llu completed=%llu soft=%llu detail=0x%08X "
            "failurePhase=%s failureCode=0x%08X failureFrame=%llu",
            unsigned(matches), phase.session, phase.generation, phase.frame, phase.render, phase.present,
            phase.viewport, phase.thread, HostProgress::Name(phase.phase), phase.enteredAt,
            now >= phase.enteredAt ? now - phase.enteredAt : 0ull, phase.startedAt,
            now >= phase.startedAt ? now - phase.startedAt : 0ull, phase.completedAt, phase.softDeadline,
            phase.detail, HostProgress::Name(phase.failurePhase), phase.failureCode, phase.failureFrame);
    }

    bool NoteLate()
    {
        if (!exchange.TakeLateNotice()) return true;
        size_t kept = 0;
        for (size_t i = 0; i < lateCount; ++i)
            if (presentAttempt >= lateFrames[i] && presentAttempt - lateFrames[i] < LateWindowFrames)
                lateFrames[kept++] = lateFrames[i];
        lateCount = kept;
        lateFrames[lateCount++] = presentAttempt;
        ReportExchange("late");
        Log("host answer late: %zu distinct requests in the last %llu game frames; shared input remains owned",
            lateCount, LateWindowFrames);
        if (lateCount > MaxLateRequests)
        {
            Fault("more than ten late answers in six hundred game frames");
            return false;
        }
        return true;
    }

    bool Receipt(uint64_t deadline)
    {
        const auto state = exchange.Poll(SoftLimit(deadline));
        if ((state == Exchange::State::Late || state == Exchange::State::Ready) && !NoteLate()) return false;
        if (state == Exchange::State::Ready)
        {
            if (exchange.discarded || !pending || pending == 1 || pending % 600 == 0)
                Log("ipc session=%llu generation=%llu frame=%llu kind=%u ipcSendMs=%.3f ipcWaitMs=%.3f",
                      host.session, generation, pending, unsigned(exchange.kind), exchange.sendMs, exchange.waitMs);
            return true;
        }
        if (state == Exchange::State::NotIssued)
        {
            ReportExchange("local-unposted");
            if (!RetireNotIssued()) Fault("unposted lifecycle frame identity mismatch");
            return false;
        }
        NativeSurface(true);
        if (state == Exchange::State::Fault)
        {
            ReportExchange("fault");
            Fault("host request failed or reached its retirement deadline; see HF2-IPC and HF2-PHASE");
        }
        else
        {
            if (!exchangeSoftReported) { ReportExchange("soft-miss"); exchangeSoftReported = true; }
            localIpcSkipped = true;
        }
        return false;
    }

    bool DrainControl(uint64_t deadline)
    {
        if (!exchange.active || exchange.kind == Kind::LifecycleFrame) return true;
        if (!Receipt(deadline)) return false;
        const auto& ack = exchange.ack;
        if (ack.generation != generation)
        {
            Fault("wrong stage in control receipt");
            return false;
        }
        switch (exchange.kind)
        {
        case Kind::Drop:
            if (ack.result != Result::Ready) { Fault("stage drop failed"); return false; }
            built = stageSetupPending = fenceSetupPending = dropRequested = false;
            stage.Release();
            break;
        case Kind::Build:
            if (ack.result != Result::Ready)
            {
                if (ack.result == Result::Unhooked) ++status.unhooked;
                Fault("host refused stage build");
                return false;
            }
            built = stageSetupPending = fenceSetupPending = true;
            sourcePacing.Reset();
            break;
        case Kind::Depth:
            if constexpr (DepthStage<typename Api::Stage>) stage.DepthAnswered(ack.result == Result::Ready);
            stageSetupPending = false;
            break;
        case Kind::GameFence:
            if constexpr (GameFenceStage<typename Api::Stage>) stage.FenceAnswered(ack.result == Result::Ready);
            Log("stage %llu: game-side shared fence %s by the host", generation,
                ack.result == Result::Ready ? "taken" : "refused");
            break;
        default:
            Fault("unexpected control receipt");
            return false;
        }
        return true;
    }

    bool Control(Kind kind, const void* data, uint32_t bytes, uint64_t deadline, bool& issued)
    {
        issued = exchange.Begin(host.pipe.value, host.process.value, kind, data, bytes, GetTickCount64(),
                                SoftLimit(deadline), deadline);
        if (issued) exchangeSoftReported = false;
        if (!issued) { localIpcSkipped = true; NativeSurface(true); return false; }
        return DrainControl(deadline);
    }

    void Drop()
    {
        if (quarantined)
        {
            // Process exit, not a timeout or an ignored late ACK, permits release.
            if (host.QuarantineExited())
            {
                stage.Release();
                host.Retire();
                quarantined = false;
            }
            return;
        }
        const auto deadline = IpcDeadline();
        dropRequested = true;
        if (!DrainControl(deadline) || (!Answer() && !deferred)) return;
        if (built)
        {
            bool issued = false;
            Control(Kind::Drop, nullptr, 0, deadline, issued);
            return;
        }
        dropRequested = stageSetupPending = fenceSetupPending = false;
        stage.Release();
    }

    bool Connect(Device* game)
    {
        LUID luid {};
        KANE_DIAG("Connect entered");
        if (!(window = Api::Window(game, focus)) || !Api::Luid(game, luid))
        { KANE_DIAG("Connect failed: window=%p or adapter LUID lookup failed", window); return false; }
        windowPresentedAt = GetTickCount64();
        HookGame(window, focus);
        startLuid = luid;
        ++status.hostStarts;
        starter.reset(CreateThread(nullptr, 0, StartHost, this, 0, nullptr));
        return static_cast<bool>(starter);
    }
    // A named WINAPI function: on x86 only MSVC converts a lambda to a __stdcall thread routine.
    static DWORD WINAPI StartHost(LPVOID context)
    {
        auto owner = static_cast<Bridge*>(context);
        KANE_DIAG("host worker entered");
        owner->host.Retire();
        return owner->host.Start(owner->startLuid, owner->window) ? 1 : 0;
    }

    // Up once the host answered its Hello; until then the game presents natively.
    bool Started()
    {
        if (link == Link::Starting && WaitForSingleObject(starter.value, 0) == WAIT_OBJECT_0)
        {
            DWORD started = 0;
            GetExitCodeThread(starter.value, &started);
            starter.reset();
            if (!started)
            {
                Fault("start");
                return false;
            }
            link = Link::Up;
            sinceStart = 0;
            frameAcknowledged = false;
            warmupLastPresent = presentAttempt + StartupFrameCount - 1;
            lateCount = 0;
            pipelined = Setting(L"Pipelined", true);
            Log("host %u connected for window %p", status.hostStarts, window);
            Log("host warmup API unavailable; frame requests in first %llu game Presents use %lu ms answer deadline (%lu ms soft)",
                StartupFrameCount, StartupFrameAnswerTimeoutMs, GameplaySoftMs);
        }
        return link == Link::Up;
    }

    // The child window comes from the game window's thread; until it has made one, the game presents
    // natively. Asked again every 3 s while none has come.
    bool Surface()
    {
        if (!surface)
        {
            const HWND made = madeSurface.exchange(nullptr);
            if (made && GetAncestor(made, GA_PARENT) == window)
                takenSurface = surface = made;
            else if (made && IsWindow(made))
                PostMessageW(GetAncestor(made, GA_PARENT), surfaceRequest, 0, LPARAM(made));
        }
        if (!surface)
        {
            const ULONGLONG now = GetTickCount64();
            if (surfaceAsked && now - surfaceAskedAt < 3000)
                return false;
            if (surfaceAsked)
                Log("no child window from the game window's thread after 3 s; asking again");
            surfaceAsked = PostMessageW(window, surfaceRequest, 1, 0) != FALSE;
            surfaceAskedAt = now;
            return false;
        }
        surfaceAsked = false;
        // The child follows the game window's client area (not while it is minimized).
        RECT client {}, child {};
        if (!IsIconic(window) && GetClientRect(window, &client) && GetClientRect(surface, &child) &&
            (client.right != child.right || client.bottom != child.bottom))
            SetWindowPos(surface, nullptr, 0, 0, client.right, client.bottom,
                         SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOMOVE | SWP_ASYNCWINDOWPOS);
        return true;
    }

    // format is the back buffer's, in the game's API.
    bool Ensure(Device* game, UINT width, UINT height, uint32_t format)
    {
        if (quarantined || disabled) return false;
        const auto deadline = IpcDeadline();
        if (!DrainControl(deadline)) return false;
        const bool same = device == game && stage.width == width && stage.height == height && stage.format == format;
        if (dropRequested || !same)
        {
            Drop();
            if (link != Link::Up || localIpcSkipped || dropRequested) return false;
            device = game;
        }
        if (!built)
        {
            if (stage.width != width || stage.height != height || stage.format != format || !stage.Made())
            {
                stage.Release();
                if (!stage.Make(game, width, height, format, Setting(L"SharedMemory", false)))
                    return false;
                stage.width = width;
                stage.height = height;
                stage.format = format;
            }
            dx9wire::Build request;
            request.generation = ++generation;
            request.window = static_cast<uint32_t>(reinterpret_cast<uintptr_t>(surface));
            request.width = stage.width;
            request.height = stage.height;
            request.format = stage.wire;
            request.pitch = stage.width * 4;
            HANDLE duplicatedSection = nullptr;
            if (stage.shared)
            {
                request.transport = Transport::SharedTexture;
                request.handle = static_cast<uint32_t>(reinterpret_cast<uintptr_t>(stage.shared));
            }
            else
            {
                if (!DuplicateHandle(GetCurrentProcess(), stage.section.value, host.process.value, &duplicatedSection, 0, FALSE,
                                     DUPLICATE_SAME_ACCESS))
                    return false;
                request.transport = Transport::SharedMemory;
                request.handle = reinterpret_cast<uintptr_t>(duplicatedSection);
            }
            status.transport = static_cast<uint32_t>(request.transport);
            status.width = stage.width;
            status.height = stage.height;
            bool buildIssued = false;
            // The host makes its swap chain here, and OptiScaler with it the frame generation swap chain.
            if (!Control(Kind::Build, &request, sizeof(request), deadline, buildIssued))
            {
                if (!buildIssued)
                {
                    if (duplicatedSection)
                    {
                        // The helper has never seen this handle. Take back and close its duplicate.
                        Handle reclaimed;
                        (void)DuplicateHandle(host.process.value, duplicatedSection, GetCurrentProcess(), &reclaimed.value,
                                              0, FALSE, DUPLICATE_CLOSE_SOURCE | DUPLICATE_SAME_ACCESS);
                    }
                    stage.Release();
                }
                return false;
            }
        }
        if (!stageSetupPending) return built;
        if constexpr (GameFenceStage<typename Api::Stage>)
        {
            if (fenceSetupPending)
            {
                fenceSetupPending = false; // offered once per stage; a deferred receipt is drained above
                dx9wire::GameFence fence;
                if ((host.capabilities & HostGameFence) && (host.capabilities & HostLifecycleFrame) &&
                    stage.FenceBuild(fence, host.process.value))
                {
                    fence.generation = generation;
                    bool fenceIssued = false;
                    if (!Control(Kind::GameFence, &fence, sizeof(fence), deadline, fenceIssued))
                    {
                        if (!fenceIssued) stage.FenceReclaim(host.process.value, fence.handle);
                        return false;
                    }
                }
            }
        }
        if constexpr (DepthStage<typename Api::Stage>)
        {
            // Only to a host that said it reads it; any other host keeps the frames it had.
            dx9wire::Depth depth;
            if ((host.capabilities & HostDepth) && stage.DepthBuild(depth) &&
                (depth.format == DXGI_FORMAT_R32_FLOAT || (host.capabilities & HostPackedDepth)))
            {
                depth.generation = generation;
                bool depthIssued = false;
                if (!Control(Kind::Depth, &depth, sizeof(depth), deadline, depthIssued))
                {
                    return false;
                }
                const bool taken = exchange.ack.result == Result::Ready;
                Log("stage %llu: scene depth %ux%u %s by the host", generation, depth.width, depth.height,
                    taken ? "taken" : "refused");
            }
            else stage.DepthAnswered(false);
        }
        stageSetupPending = false;
        sourcePacing.Reset();
        pacingReported = false;
        ackSamples = currentWaitSamples = 0;
        ackWaitSumMs = ackWaitMaxMs = ackAgeSumMs = ackAgeMaxMs = 0;
        Log("stage %llu: %ux%u %s format %u through %s: %s", generation, stage.width, stage.height, Api::Name,
            static_cast<unsigned>(format), stage.shared ? "a shared texture" : "shared memory",
            built ? "ready" : "refused");
        return built;
    }

    // True when the host presented this frame and the game's Present must be skipped.
    bool Present(Device* game, Back* back, const RECT* source, const RECT* dest, bool changedOwner = false)
    {
        deferred = false;
        localIpcSkipped = false;
        if (quarantined)
        {
            Drop(); // non-blocking exit observation; never recapture an unsafe stage
            return false;
        }
        // A failed/abandoned frame must never leave a private prefetch for a later Present.
        if constexpr (requires { stage.DiscardPreparedCapture(); })
            stage.DiscardPreparedCapture();
        if (disabled || !back)
        { KANE_DIAG("bridge skipped: disabled=%u back=%p", unsigned(disabled), back); return false; }
        struct IpcScope
        {
            uint64_t& slot;
            uint64_t previous;
            ~IpcScope() { slot = previous; }
        } ipcScope {activeIpcDeadline, activeIpcDeadline}, captureScope {captureLimit, captureLimit};
        activeIpcDeadline = frameAcknowledged ? Deadline(GameplayAnswerTimeoutMs) : 0;
        if (ipcScope.previous && activeIpcDeadline)
            activeIpcDeadline = std::min(activeIpcDeadline, ipcScope.previous);
        if (activeIpcDeadline) captureLimit = SoftLimit(activeIpcDeadline);
        if (changedOwner)
        {
            Drop();
            if (dropRequested || localIpcSkipped || disabled) return false;
        }
        const auto thisPresent = ++presentAttempt;
        UINT width = 0, height = 0;
        uint32_t format = 0;
        HWND focusNow = nullptr;
        const HWND now = Api::Window(game, focusNow);
        if (!now || !Api::Describe(back, width, height, format))
        { KANE_DIAG("bridge skipped: window=%p or backbuffer description failed", now); return false; }
        KANE_DIAG("bridge reached: window=%p size=%ux%u format=%u", now, width, height, format);
        // The host serves one window. Another device of the game presenting to another window (a
        // launcher, a video or a tool view) is presented natively while the host's window is still
        // shown and presented to; a game that has moved to a new window gets a new host there (below).
        const ULONGLONG tick = GetTickCount64();
        if (window && now != window && game != device && IsWindow(window) && IsWindowVisible(window) &&
            tick - windowPresentedAt < 1000)
            return false;
        if (now == window)
        {
            windowPresentedAt = tick;
            if (link == Link::Up)
                nativePresentKey = {host.session, thisPresent, thisPresent, generation, 1};
        }
        // A provisional buffer (The Sims 4 shows 16x16 first). Once the host owns the window its last
        // frame stays up rather than the game's API presenting under it.
        if (width < 64 || height < 64)
        { KANE_DIAG("provisional backbuffer %ux%u", width, height); return link == Link::Up; }
        if (link == Link::Down)
        {
            if (tick < retryAt)
                return false;
            if (!Connect(game))
            {
                Fault("start");
                return false;
            }
            link = Link::Starting;
        }
        if (!Started())
        { KANE_DIAG("bridge waiting: Started not ready"); return false; }
        // CPU-readback D3D9 can prepare its PRIVATE surface while the host still owns the
        // previous shared-memory frame. No shared colour/depth write is permitted here.
        // Keep first frames, new stages/devices/windows and synchronous mode on the old order.
        bool preparedOk = true;
        if constexpr (requires { stage.PrepareReadback(game, back, source, dest, window); })
            if (pipelined && pending && !exchange.discarded && built && game == device && now == window &&
                surface && IsWindow(surface) && stage.width == width && stage.height == height &&
                stage.format == format && !Api::Lost(game))
                preparedOk = stage.PrepareReadback(game, back, source, dest, window);
        if (!DrainControl(IpcDeadline()) || !Answer())
        { KANE_DIAG("bridge waiting: Answer not ready"); return false; }
        if (!preparedOk)
        {
            Fault("the private frame readback failed");
            return false;
        }
        // A local readback or a parked game thread may consume this callback's
        // budget. The prior frame is acknowledged; no new peer work exists yet.
        if (activeIpcDeadline && !Remaining(SoftLimit(activeIpcDeadline))) { NativeSurface(true); return false; }
        // A game that releases its window and device and makes new ones: the host's swap chain is on a
        // child of the old window, so the new window gets a new host.
        if (now != window)
        {
            Restart("the game presents to a new window");
            return false;
        }
        if (surface && !IsWindow(surface))
        {
            Restart("its child window is gone");
            return false;
        }
        // A lost plain D3D9 device (a lock screen, a display mode change) cannot hand its frame over. It
        // presents natively, which gives the game the D3DERR_DEVICELOST it resets on, and the host is
        // kept.
        if (Api::Lost(game))
        {
            if (!lost)
                Log("the game's device is lost; presenting natively until it is reset");
            lost = true;
            return false;
        }
        lost = false;
        if (!Surface())
            return false;
        if (!Ensure(game, width, height, format))
        {
            // A host that cannot resize its swap chain (XeFG refuses while anything holds a back
            // buffer) is replaced by a new one at the new size straight away.
            if (link == Link::Up && !localIpcSkipped)
                Fault("the host could not take the new back buffer", true);
            return false;
        }
        if (!stage.Capture(game, back, source, dest, window))
        {
            if (captureLimit && !Remaining(captureLimit)) NativeSurface(true);
            else Fault("the frame could not be handed over");
            return false;
        }
        if (activeIpcDeadline && !Remaining(SoftLimit(activeIpcDeadline))) { NativeSurface(true); return false; }
        dx9wire::Frame request;
        request.generation = generation;
        request.id = frame + 1;
        request.syncInterval = Interval(game);
        if (host.capabilities & HostDeferred) request.syncInterval |= FrameDeferredAck;
        if constexpr (DepthStage<typename Api::Stage>)
            if (stage.DepthFrame())
                request.syncInterval |= FrameDepth;
        {
            std::lock_guard guard(typedLock);
            request.textCount = static_cast<uint32_t>(std::min<size_t>(typed.size(), std::size(request.text)));
            std::copy_n(typed.begin(), request.textCount, request.text);
        }
        if constexpr (GameFenceStage<typename Api::Stage>)
            if (stage.FenceFrame())
            {
                request.syncInterval |= FrameGameFence;
                const uint32_t textCount = request.textCount; // packed field: copy, never bind a reference
                request.textCount = (std::min)(textCount, 12u);
                const uint64_t value = stage.FenceValue();
                std::memcpy(&request.text[12], &value, sizeof(value));
            }
        pendingPosted = Clock::now();
        pendingStartedAt = GetTickCount64();
        pendingDeadline = FrameDeadline();
        pendingWaitCurrent = childHidden || sourcePacing.WaitForCurrentFrame(pipelined);
        // Set ownership before posting: even a partial write may reach the host.
        pending = request.id;
        const uint64_t soft = pendingDeadline - (FrameAnswerBudgetMs() - GameplaySoftMs);
        const FrameLifecycle::FrameIdentity identity {host.session, thisPresent, thisPresent, generation, 1};
        const LifecycleFrame packet {request, FrameKey::From(identity), soft};
        const bool issued = exchange.Begin(host.pipe.value, host.process.value, Kind::LifecycleFrame, &packet,
                                           sizeof(packet), pendingStartedAt, soft, pendingDeadline);
        if (issued)
        {
            exchangeSoftReported = false;
            frame = request.id;
            status.typed += request.textCount;
            std::lock_guard guard(typedLock);
            typed.erase(0, request.textCount);
        }
        else pending = 0; // no wire operation: retain input and retry a later frame
        if (!issued) { NativeSurface(true); return false; }
        if (!pendingWaitCurrent && !exchange.Posted())
        {
            exchange.discarded = true;
            NativeSurface(true);
            return false;
        }
        // The previous Ack drained before capture, so overlap remains bounded to
        // one host frame. Host XeLL timing does not override Pipelined=true: its
        // sleep cannot pace input in the game's already-started next frame.
        return pendingWaitCurrent ? Answer() : true;
    }

    // Collects the answer to the frame in flight; false when the host failed it.
    bool Answer()
    {
        deferred = false;
        if (!pending)
            return true;
        const uint64_t id = pending;
        const auto waitStarted = Clock::now();
        if (!Receipt(activeIpcDeadline ? activeIpcDeadline : pendingDeadline)) return false;
        const auto& ack = exchange.ack;
        pending = 0;
        frameAcknowledged = true;
        const auto collected = Clock::now();
        if (ack.result == Result::DeviceLost)
        {
            Log("host reports its device lost (reason %08X)", ack.error);
            Fault("device lost");
            return false;
        }
        if (ack.result == Result::NativeFallback ||
            (exchange.discarded && (ack.result == Result::Presented || ack.result == Result::Deferred)))
        {
            // This receipt retires the old input. Its presentation opportunity is over.
            NativeSurface(true);
            localIpcSkipped = true;
            return false;
        }
        if (ack.frame == id && ack.generation == generation && ack.result == Result::Deferred &&
            (host.capabilities & HostDeferred) && ack.error == 0x887A000Au) // DXGI_ERROR_WAS_STILL_DRAWING
        {
            // The host has completed its shared-input copy before this ACK.
            // Keep the stage/context, but do not count or acknowledge a visible Present.
            deferred = true;
            return false;
        }
        if (ack.result != Result::Presented || ack.frame != id || ack.generation != generation)
        {
            Fault("the host could not present");
            return false;
        }
        NativeSurface(false);
        status.state = ack.state;
        sourcePacing.Observe((ack.state & StateSourcePacing) != 0);
        const double waitMs = std::chrono::duration<double, std::milli>(collected - waitStarted).count();
        const double ageMs = std::chrono::duration<double, std::milli>(collected - pendingPosted).count();
        ++ackSamples;
        currentWaitSamples += pendingWaitCurrent ? 1u : 0u;
        ackWaitSumMs += waitMs;
        ackWaitMaxMs = std::max(ackWaitMaxMs, waitMs);
        ackAgeSumMs += ageMs;
        ackAgeMaxMs = std::max(ackAgeMaxMs, ageMs);
        const auto now = GetTickCount64();
        // A producer may stop/restart during occlusion. Rate-limit changes and
        // aggregate timings; these are CPU/IPC waits, not GPU or input latency.
        if ((!pacingReported || pacingReportedRunning != sourcePacing.Running()) &&
            (!pacingReported || now - pacingReportedAt >= 1000))
        {
            Log("stage %llu bridge mode: %s, host timing %u, first-stage Ack validated; Ack wait %.3f ms",
                generation, pipelined ? "pipelined (one outstanding)" : "synchronous",
                sourcePacing.Running() ? 1u : 0u, waitMs);
            pacingReported = true;
            pacingReportedRunning = sourcePacing.Running();
            pacingReportedAt = now;
        }
        if (ackSamples >= 600)
        {
            Log("stage %llu bridge timing: %u Acks, current waits %u, Ack wait mean/max %.3f/%.3f ms, "
                "post-to-Ack mean/max %.3f/%.3f ms, host timing %u",
                generation, ackSamples, currentWaitSamples, ackWaitSumMs / ackSamples, ackWaitMaxMs,
                ackAgeSumMs / ackSamples, ackAgeMaxMs, sourcePacing.Running() ? 1u : 0u);
            ackSamples = currentWaitSamples = 0;
            ackWaitSumMs = ackWaitMaxMs = ackAgeSumMs = ackAgeMaxMs = 0;
        }
        MenuChanged((ack.state & StateMenu) != 0);
        status.menuFrames += menuOpen ? 1 : 0;
        ++sinceStart;
        if (++status.bridged == 1)
            Log("first frame presented by the host");
        return true;
    }
};

} // namespace

extern "C" BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID)
{
    if (reason == DLL_PROCESS_ATTACH)
    {
        self = module;
        DisableThreadLibraryCalls(module);
        wchar_t path[MAX_PATH] {};
        GetModuleFileNameW(module, path, MAX_PATH);
        hostFolder = std::filesystem::path(path).parent_path() / L"OptiScaler64";
    }
    return TRUE;
}

extern "C" void WINAPI _OptiScalerX86Status(ProxyStatus* out)
{
    std::lock_guard guard(lock);
    if (out)
        *out = status;
}
