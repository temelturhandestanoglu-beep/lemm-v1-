#pragma once
#include <menu/GameAdviceTrial.h>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <locale>
#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif

namespace GameAdvice
{
enum class Bridge : unsigned { Unknown, DX9, DXGI, GL };
inline Bridge BridgeApi(std::wstring_view pipe, std::wstring_view pid, unsigned owner)
{
    if (!owner || pid != std::to_wstring(owner)) return Bridge::Unknown;
    for (const auto& [prefix, kind] : {
             std::pair{LR"(\\.\pipe\opti-dx9-x86-)", Bridge::DX9},
             std::pair{LR"(\\.\pipe\opti-dxgi-x86-)", Bridge::DXGI},
             std::pair{LR"(\\.\pipe\opti-gl-x86-)", Bridge::GL} })
    {
        const auto head = prefix + std::to_wstring(owner) + L"-";
        if (pipe.starts_with(head) && pipe.size() > head.size() &&
            pipe.find_first_not_of(L"0123456789",head.size()) == pipe.npos) return kind;
    }
    return Bridge::Unknown;
}
// Opaque local index, not authentication. Never serialize a path, user name or raw game evidence.
inline uint64_t Index(std::string_view bytes, uint64_t hash = 14695981039346656037ull)
{
    for (unsigned char ch : bytes) hash = (hash ^ ch) * 1099511628211ull;
    return hash;
}
inline uint64_t GameKey(std::string_view path, std::string_view version, unsigned origin, unsigned api)
{
    if (!origin || !api || path.size() < 4 || path[1] != ':' || (path[2] != '/' && path[2] != '\\') ||
        Leaf(path).empty() || SharedHost(path)) return 0;
    return Index(std::to_string(origin) + "/" + std::to_string(api), Index(version,Index(path)));
}
struct Preference
{
    unsigned mode = 0, profile = 0;
    float power = 2, amount = 1;
    unsigned locks = 0;
    bool operator==(const Preference&) const = default;
    bool Valid() const
    {
        return mode <= 1 && profile <= 2 && InRange(power,1,3) && InRange(amount,0,1) && !(locks & ~30u);
    }
};
enum class Command { Load, Save, Forget };
enum class ResultCode { Unavailable, Missing, Loaded, Saved, Conflict, Corrupt, Forgotten, Error };
struct Record
{
    ResultCode status = ResultCode::Unavailable;
    uint64_t version = 0;
    Preference value {};
};
inline std::string Encode(uint64_t key, uint64_t version, Preference p)
{
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out << "LGA1 " << key << ' ' << version << ' ' << p.mode << ' ' << p.profile << ' '
        << std::bit_cast<uint32_t>(p.power) << ' ' << std::bit_cast<uint32_t>(p.amount) << ' ' << p.locks;
    const auto body = out.str();
    return body + " " + std::to_string(Index(body)) + "\n";
}
inline Record Decode(const std::string& text, uint64_t key)
{
    std::istringstream in(text);
    in.imbue(std::locale::classic());
    std::string schema;
    uint64_t fileKey, version;
    uint32_t power, amount;
    Preference p;
    if (in >> schema >> fileKey >> version >> p.mode >> p.profile >> power >> amount >> p.locks)
    {
        p.power = std::bit_cast<float>(power);
        p.amount = std::bit_cast<float>(amount);
        if (version && p.Valid() && text == Encode(key,version,p)) return {ResultCode::Loaded,version,p};
    }
    return {ResultCode::Corrupt};
}
namespace fs = std::filesystem;
inline fs::path ProfilePath(const fs::path& dir, uint64_t key)
{
    return dir / (std::to_string(key) + ".lga");
}
// Serialize check-and-replace across processes. A failed or interrupted write never truncates the profile.
struct FileLock
{
#ifdef _WIN32
    HANDLE file;
    explicit FileLock(const fs::path& path)
        : file(CreateFileW(path.c_str(), GENERIC_WRITE | DELETE, 0, nullptr, OPEN_ALWAYS,
                           FILE_ATTRIBUTE_TEMPORARY | FILE_FLAG_DELETE_ON_CLOSE, nullptr)) {}
    bool Held() const { return file != INVALID_HANDLE_VALUE; }
    ~FileLock() { if (Held()) CloseHandle(file); }
#else
    int fd;
    explicit FileLock(const fs::path& path) : fd(open(path.c_str(), O_CREAT | O_RDWR, 0600)) {}
    bool Held() const { return fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0; }
    ~FileLock() { if (fd >= 0) close(fd); }
#endif
};
inline Record Store(const fs::path& dir, uint64_t key, Command cmd, uint64_t expected, Preference p) noexcept
try
{
    if (!key || dir.empty() || (cmd == Command::Save && !p.Valid())) return {};
    const auto path = ProfilePath(dir,key);
    auto read = [&]() -> Record {
        if (!fs::exists(path)) return {ResultCode::Missing};
        std::ifstream file(path,std::ios::binary);
        char data[192];
        if (!file) return {ResultCode::Error};
        file.read(data,sizeof data);
        if (file.bad()) return {ResultCode::Error};
        return file.eof() ? Decode(std::string(data,size_t(file.gcount())),key) : Record{ResultCode::Corrupt};
    };
    if (cmd == Command::Load) return read();
    fs::create_directories(dir);
    FileLock lock(dir / (std::to_string(key) + ".lock"));
    if (!lock.Held()) return {ResultCode::Conflict};
    const auto old = read();
    if (old.status != ResultCode::Loaded && old.status != ResultCode::Missing) return old;
    if (old.version != expected) return {ResultCode::Conflict};
    if (cmd == Command::Forget)
    {
        if (old.version) fs::remove(path);
        return {ResultCode::Forgotten};
    }
    if (expected == UINT64_MAX) return {ResultCode::Error};
    // A fresh revision also detects delete/recreate between a read and a write.
    const auto tick = std::chrono::system_clock::now().time_since_epoch().count();
    const uint64_t next = uint64_t(tick) > expected ? uint64_t(tick) : expected + 1;
    const auto tmp = dir / (std::to_string(key) + ".tmp");
    std::ofstream file(tmp,std::ios::binary | std::ios::trunc);
    file << Encode(key,next,p);
    file.close();
    if (!file) return {ResultCode::Error};
#ifdef _WIN32
    if (!MoveFileExW(tmp.c_str(),path.c_str(),MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
        return {ResultCode::Error};
#else
    fs::rename(tmp,path);
#endif
    return {ResultCode::Saved,next,p};
}
catch (...) { return {ResultCode::Error}; }
}
