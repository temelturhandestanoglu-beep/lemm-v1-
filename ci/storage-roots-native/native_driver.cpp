#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include "production/MochizukiStorageRoots.h"

namespace fs = std::filesystem;
namespace ms = mochi::storage;

static std::string Utf8(const std::wstring& value)
{
    if (value.empty()) return {};
    const int length = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value.data(),
        static_cast<int>(value.size()), nullptr, 0, nullptr, nullptr);
    if (length <= 0) throw std::runtime_error("WideCharToMultiByte length failed");
    std::string result(length, '\0');
    if (WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value.data(), static_cast<int>(value.size()),
        result.data(), length, nullptr, nullptr) != length) throw std::runtime_error("WideCharToMultiByte failed");
    return result;
}

static std::string Json(const std::string& value)
{
    const char hex[] = "0123456789abcdef";
    std::string out = "\"";
    for (const unsigned char c : value) {
        if (c == '"' || c == '\\') { out += '\\'; out += static_cast<char>(c); }
        else if (c < 32) { out += "\\u00"; out += hex[c >> 4]; out += hex[c & 15]; }
        else out += static_cast<char>(c);
    }
    return out + '"';
}

static void Check(bool result, const char* reason)
{
    if (!result) throw std::runtime_error(std::string(reason) + " (Win32=" + std::to_string(GetLastError()) + ")");
}

static void Directory(const fs::path& value)
{
    std::error_code error;
    fs::create_directories(value, error);
    Check(!error && fs::is_directory(value), "create fixture directory");
}

static void File(const fs::path& value)
{
    const HANDLE handle = CreateFileW(value.c_str(), GENERIC_WRITE, FILE_SHARE_READ, nullptr,
        CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    Check(handle != INVALID_HANDLE_VALUE, "create owned fixture file");
    CloseHandle(handle);
}

static void RemoveEmptyDirectory(const fs::path& value)
{
    // RemoveDirectory removes the junction entry itself; it never visits its target.
    Check(RemoveDirectoryW(value.c_str()) != FALSE, "remove owned empty directory or junction");
}

static bool Reparse(const fs::path& value)
{
    const DWORD attributes = GetFileAttributesW(value.c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_REPARSE_POINT) != 0;
}

static std::wstring AsciiLower(std::wstring value)
{
    for (auto& c : value) if (c >= L'A' && c <= L'Z') c = static_cast<wchar_t>(c + L'a' - L'A');
    return value;
}

static bool SameFile(const fs::path& a, const fs::path& b)
{
    const auto open = [](const fs::path& path) { return CreateFileW(path.c_str(), 0,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr); };
    const HANDLE one = open(a), two = open(b);
    if (one == INVALID_HANDLE_VALUE || two == INVALID_HANDLE_VALUE) {
        if (one != INVALID_HANDLE_VALUE) CloseHandle(one);
        if (two != INVALID_HANDLE_VALUE) CloseHandle(two);
        return false;
    }
    BY_HANDLE_FILE_INFORMATION x{}, y{};
    const bool read = GetFileInformationByHandle(one, &x) && GetFileInformationByHandle(two, &y);
    CloseHandle(one); CloseHandle(two);
    return read && x.dwVolumeSerialNumber == y.dwVolumeSerialNumber &&
        x.nFileIndexHigh == y.nFileIndexHigh && x.nFileIndexLow == y.nFileIndexLow;
}

static void ModuleQuery(const fs::path& expected, HMODULE module, bool longPath)
{
    unsigned calls = 0;
    const auto file = ms::ModuleFileName([&](wchar_t* buffer, std::uint32_t capacity) -> std::uint32_t {
        ++calls;
        return GetModuleFileNameW(module, buffer, capacity);
    });
    Check(!file.empty(), "production module helper returned empty path");
    Check(SameFile(fs::path(file), expected), "actual queried module differs from loaded fixture");
    const fs::path parent(ms::ParentDirectory(file));
    Check(parent.is_absolute() && ms::PlainRoot(parent), "actual queried parent is not an existing absolute root");
    Check(ms::SamePath(parent, fs::path(file).parent_path()), "actual queried module parent differs");
    if (longPath) {
        Check(file.size() > 260, "long module test did not cross MAX_PATH");
        Check(calls >= 2, "long module helper did not grow its initial buffer");
    }
    std::cout << "{\"event\":\"module_query\",\"actual_utf16_units\":" << file.size()
              << ",\"callback_calls\":" << calls << ",\"long_path_required\":"
              << (longPath ? "true" : "false") << "}\n";
}

static void LoadedModule(const fs::path& dll, bool longPath)
{
    const HMODULE module = LoadLibraryExW(dll.c_str(), nullptr, 0);
    Check(module != nullptr, "load harmless fixture DLL");
    try {
        const FARPROC identity = GetProcAddress(module, "StorageFixtureIdentity");
        // File identity is checked by ModuleQuery; invoking an export adds no path coverage.
        Check(identity != nullptr, "harmless DLL export missing");
        ModuleQuery(dll, module, longPath);
    } catch (...) { FreeLibrary(module); throw; }
    Check(FreeLibrary(module) != FALSE, "release harmless fixture DLL");
}

struct OwnedHandle {
    HANDLE value = nullptr;
    OwnedHandle() = default;
    OwnedHandle(const OwnedHandle&) = delete;
    OwnedHandle& operator=(const OwnedHandle&) = delete;
    ~OwnedHandle() { if (value && value != INVALID_HANDLE_VALUE) CloseHandle(value); }
};

static std::wstring QuotedArgument(const std::wstring& value)
{
    std::wstring result = L"\"";
    std::size_t slashes = 0;
    for (const wchar_t c : value) {
        if (c == L'\\') { ++slashes; continue; }
        result.append(c == L'"' ? slashes * 2 + 1 : slashes, L'\\');
        result += c;
        slashes = 0;
    }
    result.append(slashes * 2, L'\\');
    return result + L'"';
}

static int LaunchLongExecutable(const fs::path& executable, const fs::path& base, const fs::path& dll)
{
    Check(executable.is_absolute() && executable.native().size() > 260,
        "native launcher requires the real absolute long executable path");
    std::wstring command = QuotedArgument(executable.native()) + L" " + QuotedArgument(L"long-exe-path") +
        L" " + QuotedArgument(base.native()) + L" " + QuotedArgument(dll.native());
    Check(command.size() < 32767, "native child command exceeds the Win32 command-line limit");

    OwnedHandle output, error, input, process, thread;
    Check(DuplicateHandle(GetCurrentProcess(), GetStdHandle(STD_OUTPUT_HANDLE), GetCurrentProcess(),
        &output.value, 0, TRUE, DUPLICATE_SAME_ACCESS) != FALSE, "duplicate inherited output pipe");
    Check(DuplicateHandle(GetCurrentProcess(), GetStdHandle(STD_ERROR_HANDLE), GetCurrentProcess(),
        &error.value, 0, TRUE, DUPLICATE_SAME_ACCESS) != FALSE, "duplicate inherited error pipe");
    SECURITY_ATTRIBUTES security {sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
    input.value = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &security,
        OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    Check(input.value != INVALID_HANDLE_VALUE, "create inherited null input handle");
    STARTUPINFOW startup {};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdOutput = output.value;
    startup.hStdError = error.value;
    startup.hStdInput = input.value;
    PROCESS_INFORMATION information {};
    std::cout << "{\"event\":\"native_long_exe_launch\",\"explicit_application_name\":true,"
              << "\"application_utf16_units\":" << executable.native().size()
              << ",\"command_utf16_units\":" << command.size() << "}\n" << std::flush;
    // .NET Process.Start passes a null application name, which limits the module token to MAX_PATH.
    // The explicit application name points to the same real long copy checked by the child.
    Check(CreateProcessW(executable.c_str(), command.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW,
        nullptr, nullptr, &startup, &information) != FALSE, "CreateProcessW explicit long application name");
    process.value = information.hProcess;
    thread.value = information.hThread;
    const DWORD wait = WaitForSingleObject(process.value, 50000);
    if (wait != WAIT_OBJECT_0) {
        const DWORD waitError = wait == WAIT_FAILED ? GetLastError() : ERROR_SUCCESS;
        const bool terminated = TerminateProcess(process.value, 124) != FALSE;
        const DWORD stopped = WaitForSingleObject(process.value, 5000);
        std::cout << "{\"event\":\"native_long_exe_exit\",\"child_exit_code\":124,\"wait_succeeded\":false,"
                  << "\"wait_result\":" << wait << ",\"wait_error\":" << waitError
                  << ",\"termination_requested\":" << (terminated ? "true" : "false")
                  << ",\"child_stopped\":" << (stopped == WAIT_OBJECT_0 ? "true" : "false") << "}\n";
        return 124;
    }
    DWORD childExit = 1;
    Check(GetExitCodeProcess(process.value, &childExit) != FALSE, "read native child exit code");
    std::cout << "{\"event\":\"native_long_exe_exit\",\"child_exit_code\":" << childExit
              << ",\"wait_succeeded\":true}\n";
    return static_cast<int>(childExit);
}

static void Run(const std::string& name, const fs::path& base, const fs::path& dll, const fs::path& executable)
{
    const auto module = base / L"module", game = base / L"game";
    const auto owned = module / L"dlssnr-amd", gameData = game / L"dlssnr-amd";
    if (name == "drive-root-parent") {
        const fs::path drive(L"C:\\");
        const fs::path parent(ms::ParentDirectory(L"C:\\MochiFixture.dll"));
        Check(parent.is_absolute() && parent == drive, "drive-root DLL parent collapsed to drive-relative C:");
        const fs::path unc(ms::ParentDirectory(L"\\\\server\\share\\MochiFixture.dll"));
        Check(unc.is_absolute() && ms::SamePath(unc, fs::path(L"\\\\server\\share\\")), "UNC share-root parent changed");
        return;
    }
    if (name == "unicode-case-trailing") {
        const auto root = base / L"Mochi-Ü-Ж-猫";
        Directory(root);
        const fs::path variant(AsciiLower(root.wstring()) + L"\\");
        Check(ms::PlainRoot(variant), "Windows did not find Unicode case-variant directory");
        Check(ms::SamePath(root, variant), "ordinal case/trailing-separator comparison changed root");
        Check(ms::SamePath(ms::Normalize(variant), root), "normalization changed Unicode root");
        return;
    }
    if (name == "actual-exe-path" || name == "long-exe-path") {
        ModuleQuery(executable, nullptr, name == "long-exe-path");
        return;
    }
    if (name == "actual-dll-path" || name == "long-dll-path") {
        LoadedModule(dll, name == "long-dll-path");
        return;
    }
    Directory(module); Directory(game);
    if (name == "entry-kind") {
        Check(ms::DirectoryEntry(owned) == ms::Entry::Missing, "absent owned directory kind");
        File(owned);
        Check(ms::DirectoryEntry(owned) == ms::Entry::Invalid, "ordinary file accepted as owned directory");
        Check(DeleteFileW(owned.c_str()) != FALSE, "remove own file"); Directory(owned);
        Check(ms::DirectoryEntry(owned) == ms::Entry::Directory, "ordinary owned directory rejected");
        return;
    }
    if (name == "local-preferred") {
        Directory(owned); Directory(gameData);
        const auto roots = ms::Resolve(module, game);
        Check(ms::Usable(roots) && ms::SamePath(roots.module, module) && ms::SamePath(roots.data, module), "local data root not preferred");
        return;
    }
    if (name == "split-root") {
        Directory(gameData);
        const auto roots = ms::Resolve(module, game);
        Check(ms::Usable(roots) && ms::SamePath(roots.module, module) && ms::SamePath(roots.data, game), "split game data root not selected");
        return;
    }
    if (name == "no-data-retains-module") {
        const auto roots = ms::Resolve(module, game);
        Check(ms::Usable(roots) && ms::SamePath(roots.data, module), "absent data changed ordinary module default");
        return;
    }
    if (name == "unsafe-local-no-fallback") {
        File(owned); Directory(gameData);
        Check(!ms::Usable(ms::Resolve(module, game)), "invalid local entry hidden by safe game fallback");
        return;
    }
    if (name == "unsafe-fallback") {
        File(gameData);
        Check(!ms::Usable(ms::Resolve(module, game)), "invalid fallback entry accepted");
        return;
    }
    if (name == "owned-junction-refused") {
        Directory(gameData);
        Check(Reparse(owned), "fixture did not create a real owned NTFS junction");
        Check(ms::DirectoryEntry(owned) == ms::Entry::Invalid && !ms::Usable(ms::Resolve(module, game)),
            "owned NTFS junction accepted or hidden by fallback");
        return;
    }
    if (name == "ancestor-junction-allowed") {
        const auto linkedGame = base / L"library-link" / L"game";
        const auto linkedModule = linkedGame / L"_storage_";
        Check(Reparse(base / L"library-link"), "fixture did not create a real ancestor junction");
        Check(!Reparse(linkedGame / L"dlssnr-amd"), "owned data unexpectedly reparse");
        const auto roots = ms::Resolve(linkedModule, linkedGame);
        Check(ms::Usable(roots) && ms::SamePath(roots.module, linkedModule) && ms::SamePath(roots.data, linkedGame),
            "legitimate library ancestor junction rejected");
        return;
    }
    if (name == "failed-read-repair") {
        File(owned);
        ms::Binding binding;
        Check(!ms::Usable(binding.Read(module, game)), "invalid initial Read unexpectedly usable");
        Check(DeleteFileW(owned.c_str()) != FALSE, "remove own invalid entry"); Directory(owned);
        const auto roots = binding.Read(module, game);
        Check(ms::Usable(roots) && ms::SamePath(roots.data, module) && binding.Bind(module, game, &module),
            "initial invalid Read poisoned later repair");
        return;
    }
    if (name == "failed-bind-repair") {
        File(owned);
        ms::Binding binding;
        Check(!binding.Bind(module, game, &module), "invalid initial Bind unexpectedly succeeded");
        Check(DeleteFileW(owned.c_str()) != FALSE, "remove own invalid entry"); Directory(owned);
        Check(binding.Bind(module, game, &module) && ms::Usable(binding.Read(module, game)), "initial invalid Bind poisoned later repair");
        return;
    }
    if (name == "bound-root-invalidation-repair") {
        Directory(owned); Directory(gameData);
        const auto replacement = base / L"replacement-junction";
        Check(Reparse(replacement), "replacement fixture is not a junction");
        ms::Binding binding;
        Check(binding.Bind(module, game, &module), "initial module bind");
        RemoveEmptyDirectory(owned);
        Check(MoveFileW(replacement.c_str(), owned.c_str()) != FALSE, "move own junction into owned entry");
        const auto invalid = binding.Read(module, game);
        Check(ms::SamePath(invalid.data, module) && !ms::Usable(invalid), "bound root silently changed after invalidation");
        Check(!binding.Bind(module, game, &module) && !binding.Bind(module, game, &game), "invalid or conflicting bound root accepted");
        RemoveEmptyDirectory(owned); Directory(owned);
        Check(binding.Bind(module, game, &module), "same repaired bound root failed to recover");
        const auto repaired = binding.Read(module, game);
        Check(ms::Usable(repaired) && ms::SamePath(repaired.data, module), "repaired root not retained");
        return;
    }
    if (name == "late-local-no-switch") {
        Directory(gameData);
        ms::Binding binding;
        Check(binding.Bind(module, game), "initial automatic split bind");
        Directory(owned);
        Check(ms::SamePath(binding.Read(module, game).data, game), "late local data retargeted committed game root");
        Check(!binding.Bind(module, game, &module) && binding.Bind(module, game, &game), "conflicting root accepted after successful bind");
        return;
    }
    if (name == "early-valid-read-pins-root") {
        ms::Binding binding;
        const auto first = binding.Read(module, game);
        Check(ms::Usable(first) && ms::SamePath(first.data, module), "ordinary early Read failed");
        Directory(gameData);
        Check(ms::SamePath(binding.Read(module, game).data, module), "later game data retargeted an already consumed root");
        Check(!binding.Bind(module, game, &game), "Create replaced early valid data root");
        return;
    }
    if (name == "requested-root-boundary") {
        Directory(owned); Directory(gameData);
        const auto outside = base / L"other"; Directory(outside); Directory(outside / L"dlssnr-amd");
        const fs::path relative(L"module");
        ms::Binding binding;
        Check(!binding.Bind(module, game, &relative), "relative request accepted");
        Check(!binding.Bind(module, game, &outside), "third directory accepted as requested root");
        const fs::path equivalent(AsciiLower(module.wstring()) + L"\\");
        Check(binding.Bind(module, game, &equivalent), "equivalent Windows root spelling rejected");
        Check(binding.Bind(module, game, &module), "idempotent equivalent bind rejected");
        Check(!binding.Bind(module, game, &game), "conflicting game root accepted");
        return;
    }
    throw std::runtime_error("unknown native case");
}

int wmain(int argc, wchar_t** argv)
{
    if (argc == 5 && std::wstring(argv[1]) == L"--launch-long-exe") {
        try { return LaunchLongExecutable(fs::path(argv[2]), fs::path(argv[3]), fs::path(argv[4])); }
        catch (const std::exception& exception) {
            std::cout << "{\"event\":\"native_long_exe_launch_error\",\"error\":" << Json(exception.what()) << "}\n";
            return 1;
        }
    }
    if (argc != 4) { std::cerr << "case, isolated fixture root and harmless DLL path are required\n"; return 64; }
    const std::string name = Utf8(argv[1]);
    bool pass = false;
    std::string error;
    try {
        const fs::path base(argv[2]);
        Check(base.is_absolute() && fs::is_directory(base) && !Reparse(base), "fixture root must be an existing plain absolute directory");
        Run(name, base, fs::path(argv[3]), fs::path(argv[0]));
        pass = true;
    } catch (const std::exception& exception) { error = exception.what(); }
    std::cout << "{\"event\":\"final\",\"case\":" << Json(name)
              << ",\"pass\":" << (pass ? "true" : "false")
              << ",\"native_windows_filesystem_executed\":true,\"source_subset_only\":true"
              << ",\"private_host_loaded\":false,\"model_loaded\":false,\"gpu_executed\":false"
              << ",\"game_executed\":false,\"full_product_executed\":false,\"error\":" << Json(error) << "}\n";
    return pass ? 0 : 1;
}
