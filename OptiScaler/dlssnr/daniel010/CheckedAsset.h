// Lemmylevni 2.0 (GPL-3.0): taken from Lemmylevni 1.1.x dlssnr/backend/NrCheckedAsset.h.
#pragma once
#include <windows.h>
#include <bcrypt.h>
#pragma comment(lib, "bcrypt.lib")
#include <array>
#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>
namespace Daniel010
{
// Hold the verified file without write/delete sharing until the caller has
// consumed the same path. Used for local assets; it never executes their code.
class CheckedAsset
{
    HANDLE file_ = INVALID_HANDLE_VALUE;

  public:
    CheckedAsset() = default;
    CheckedAsset(const CheckedAsset&) = delete;
    CheckedAsset& operator=(const CheckedAsset&) = delete;
    ~CheckedAsset()
    {
        if (file_ != INVALID_HANDLE_VALUE)
            CloseHandle(file_);
    }
    bool Open(const std::filesystem::path& path, std::uint64_t bytes, std::string_view expected)
    {
        if (file_ != INVALID_HANDLE_VALUE || !bytes || expected.size() != 64)
            return false;
        file_ = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
        if (file_ == INVALID_HANDLE_VALUE)
            return false;
        LARGE_INTEGER length {};
        if (!GetFileSizeEx(file_, &length) || length.QuadPart < 0 ||
            static_cast<std::uint64_t>(length.QuadPart) != bytes)
            return false;
        BCRYPT_ALG_HANDLE algorithm = nullptr;
        BCRYPT_HASH_HANDLE hash = nullptr;
        if (BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, 0) < 0)
            return false;
        auto result = BCryptCreateHash(algorithm, &hash, nullptr, 0, nullptr, 0, 0);
        std::array<unsigned char, 65536> buffer;
        DWORD count = 0;
        while (result >= 0)
        {
            if (!ReadFile(file_, buffer.data(), static_cast<DWORD>(buffer.size()), &count, nullptr))
            {
                result = -1;
                break;
            }
            if (!count)
                break;
            result = BCryptHashData(hash, buffer.data(), count, 0);
        }
        std::array<unsigned char, 32> digest {};
        if (result >= 0)
            result = BCryptFinishHash(hash, digest.data(), 32, 0);
        if (hash)
            BCryptDestroyHash(hash);
        BCryptCloseAlgorithmProvider(algorithm, 0);
        if (result < 0)
            return false;
        static constexpr char hex[] = "0123456789abcdef";
        std::string actual;
        for (const auto byte : digest)
        {
            actual += hex[byte >> 4];
            actual += hex[byte & 15];
        }
        return actual == expected;
    }
};
} // namespace Daniel010
