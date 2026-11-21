// Owned test process only. No vendor code, model weights, runtime DLL or GPU calls.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <string>
#include <vector>

#if defined(LM_EXTRACTOR) == defined(LM_CONVERTER)
#error Define exactly one tool role
#endif

namespace {
std::wstring Env(const wchar_t* name) {
    const DWORD size = GetEnvironmentVariableW(name, nullptr, 0);
    if (size == 0 || size > 32768) return {};
    std::vector<wchar_t> value(size);
    if (GetEnvironmentVariableW(name, value.data(), size) != size - 1) return {};
    return value.data();
}

std::wstring Full(const std::wstring& path) {
    if (path.empty()) return {};
    const DWORD size = GetFullPathNameW(path.c_str(), 0, nullptr, nullptr);
    if (size == 0 || size > 32768) return {};
    std::vector<wchar_t> value(size);
    if (GetFullPathNameW(path.c_str(), size, value.data(), nullptr) != size - 1) return {};
    return value.data();
}

bool Inside(const std::wstring& path, const std::wstring& root) {
    const auto full = Full(path);
    const auto prefix = root + L"\\";
    if (full.size() <= prefix.size() || full.size() >= 260) return false;
    if (CompareStringOrdinal(full.c_str(), static_cast<int>(prefix.size()), prefix.c_str(),
                             static_cast<int>(prefix.size()), TRUE) != CSTR_EQUAL) return false;
    // All fixture paths are owned; reject an unexpected reparse point in any existing component.
    auto part = full;
    while (part.size() >= root.size()) {
        const auto attributes = GetFileAttributesW(part.c_str());
        if (attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_REPARSE_POINT)) return false;
        const auto slash = part.find_last_of(L"\\/");
        if (slash == std::wstring::npos) break;
        part.resize(slash);
    }
    return true;
}

std::string Utf8(const std::wstring& input) {
    if (input.empty()) return {};
    const int count = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, input.data(),
                                        static_cast<int>(input.size()), nullptr, 0, nullptr, nullptr);
    if (count <= 0) return {};
    std::string output(static_cast<size_t>(count), '\0');
    if (WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, input.data(), static_cast<int>(input.size()),
                            output.data(), count, nullptr, nullptr) != count) return {};
    return output;
}

std::string Json(const std::wstring& input) {
    static constexpr char hex[] = "0123456789abcdef";
    std::string output = "\"";
    for (unsigned char c : Utf8(input)) {
        if (c == '\\' || c == '"') { output += '\\'; output += static_cast<char>(c); }
        else if (c < 32) { output += "\\u00"; output += hex[c >> 4]; output += hex[c & 15]; }
        else output += static_cast<char>(c);
    }
    output += '"';
    return output;
}

bool Write(const std::wstring& path, const char* value, DWORD bytes, bool append = false) {
    HANDLE file = CreateFileW(path.c_str(), append ? FILE_APPEND_DATA : GENERIC_WRITE, FILE_SHARE_READ,
                              nullptr, append ? OPEN_ALWAYS : CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;
    DWORD written = 0;
    const bool okay = WriteFile(file, value, bytes, &written, nullptr) && written == bytes && FlushFileBuffers(file);
    const bool closed = CloseHandle(file) != FALSE;
    return okay && closed;
}

bool ReadSmall(const std::wstring& path, std::string& bytes) {
    HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                              FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER size{};
    bool okay = GetFileSizeEx(file, &size) && size.QuadPart >= 0 && size.QuadPart <= 4096;
    if (okay) {
        bytes.resize(static_cast<size_t>(size.QuadPart));
        DWORD received = 0;
        okay = ReadFile(file, bytes.data(), static_cast<DWORD>(bytes.size()), &received, nullptr) &&
               received == bytes.size();
    }
    const bool closed = CloseHandle(file) != FALSE;
    return okay && closed;
}

std::string Hex(const std::string& bytes) {
    static constexpr char digits[] = "0123456789abcdef";
    std::string result;
    for (unsigned char byte : bytes) { result += digits[byte >> 4]; result += digits[byte & 15]; }
    return result;
}
}

int wmain(int argc, wchar_t** argv) {
#ifdef LM_EXTRACTOR
    const wchar_t* role = L"extractor";
    const int wanted = 3;
#else
    const wchar_t* role = L"converter";
    const int wanted = 4;
#endif
    const auto root = Full(Env(L"LM_NATIVE_ROOT"));
    const auto log = Full(Env(L"LM_NATIVE_LOG"));
    const auto mode = Env(L"LM_NATIVE_MODE");
    std::vector<wchar_t> module_buffer(32768);
    const DWORD module_count = GetModuleFileNameW(nullptr, module_buffer.data(), static_cast<DWORD>(module_buffer.size()));
    if (module_count == 0 || module_count >= module_buffer.size() || root.empty() ||
        log != root + L"\\native-events.jsonl" || !Inside(log, root)) return 96;
    const std::wstring module(module_buffer.data(), module_count);
    bool okay = argc == wanted && Inside(module, root);
    for (int i = 1; i < argc; ++i) okay = okay && Inside(argv[i], root);
    int result = 97;
    bool output_written = false, source_mutated = false, stderr_written = false;
    std::string output_bytes;
    if (okay) {
#ifdef LM_EXTRACTOR
        const std::wstring output = std::wstring(argv[2]) + L"\\dlssnr.bin";
        okay = Inside(output, root) &&
            (mode == L"extract-ok" || mode == L"extract-stderr" || mode == L"extract-fail-valid" ||
             mode == L"extract-bad-output" || mode == L"extract-mutate");
        if (okay) {
            const std::string data = mode == L"extract-bad-output" ? "wrong extracted model fixture" : "recovered classic fixture";
            output_written = Write(output, data.data(), static_cast<DWORD>(data.size()));
            okay = output_written && ReadSmall(output, output_bytes);
            if (okay && mode == L"extract-mutate") { source_mutated = Write(argv[1], "!", 1, true); okay = source_mutated; }
            result = mode == L"extract-fail-valid" ? 7 : 0;
        }
#else
        const std::wstring output = argv[3];
        okay = Inside(output, root) && (mode == L"convert-fail" || mode == L"convert-fail-partial" || mode == L"convert-ok");
        if (okay) {
            if (mode == L"convert-ok" || mode == L"convert-fail-partial") {
                const std::string data = mode == L"convert-ok" ? "converted int4 fixture" : "partial int4 fixture";
                output_written = Write(output, data.data(), static_cast<DWORD>(data.size()));
                okay = output_written && ReadSmall(output, output_bytes);
            }
            result = mode == L"convert-ok" ? 0 : 7;
        }
#endif
        if (okay && (mode == L"extract-stderr" || mode == L"convert-fail-partial")) {
            const char message[] = "LM_NATIVE_FIXTURE_STDERR\n";
            DWORD written = 0;
            stderr_written = WriteFile(GetStdHandle(STD_ERROR_HANDLE), message, static_cast<DWORD>(sizeof(message) - 1), &written, nullptr) &&
                             written == sizeof(message) - 1;
            okay = stderr_written;
        }
    }
    if (!okay) result = 97;
    std::string event = "{\"event\":\"native_model_tool\",\"role\":" + Json(role) +
        ",\"pid\":" + std::to_string(GetCurrentProcessId()) + ",\"module\":" + Json(module) +
        ",\"mode\":" + Json(mode) + ",\"exit_code\":" + std::to_string(result) + ",\"argv\":[";
    for (int i = 0; i < argc; ++i) { if (i) event += ','; event += Json(argv[i]); }
    event += "],\"stderr_written\":" + std::string(stderr_written ? "true" : "false") +
             ",\"output_written\":" + (output_written ? "true" : "false") +
             ",\"output_bytes\":" + std::to_string(output_bytes.size()) +
             ",\"output_hex\":\"" + Hex(output_bytes) + "\"" +
             ",\"source_mutated\":" + (source_mutated ? "true" : "false") + "}\n";
    if (!Write(log, event.data(), static_cast<DWORD>(event.size()), true)) return 98;
    return result;
}
