#pragma once
#include "nr_experimental_weights.hpp"
#include <array>
#include <filesystem>
#include <fstream>
#include <string>
#ifdef _WIN32
#include <windows.h>
#endif

namespace nr::identity {
// Builder-thread only. The same read handle stays alive until the constructor
// has consumed the weights. Failure changes identity availability, never the
// selected model or the pre-existing model-loading fallback policy.
class FilePin {
    std::string hash_;
    uint64_t bytes_=0;
    bool protected_=false;
#ifdef _WIN32
    HANDLE file_=INVALID_HANDLE_VALUE;
#endif
public:
    explicit FilePin(const std::filesystem::path& path) noexcept {
        try {
            experimental::Sha256 hash;
            std::array<uint8_t,65536> buffer{};
#ifdef _WIN32
            file_=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                              FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
            if(file_==INVALID_HANDLE_VALUE) return;
            LARGE_INTEGER size{};
            if(!GetFileSizeEx(file_,&size)||size.QuadPart<=0||uint64_t(size.QuadPart)>(4ull<<30)) return;
            const uint64_t expected=uint64_t(size.QuadPart);
            while(bytes_<expected) {
                DWORD got=0;const DWORD request=DWORD(std::min<uint64_t>(buffer.size(),expected-bytes_));
                if(!ReadFile(file_,buffer.data(),request,&got,nullptr)||got!=request) {bytes_=0;return;}
                hash.update(buffer.data(),got);bytes_+=got;
            }
            hash_=hash.hex();protected_=true;
#else
            // Unit tests can verify the streaming hash on Linux. A POSIX stream
            // does not deny writers; it must never claim protected loading.
            std::ifstream file(path,std::ios::binary|std::ios::ate);
            if(!file) return;
            const auto size=file.tellg();
            if(size<=0||uint64_t(size)>(4ull<<30)) return;
            const uint64_t expected=uint64_t(size);file.seekg(0);
            while(bytes_<expected) {
                const auto count=std::streamsize(std::min<uint64_t>(buffer.size(),expected-bytes_));
                if(!file.read(reinterpret_cast<char*>(buffer.data()),count)) {bytes_=0;return;}
                hash.update(buffer.data(),std::size_t(count));bytes_+=uint64_t(count);
            }
            hash_=hash.hex();
#endif
        } catch(...) {hash_.clear();bytes_=0;protected_=false;}
    }
    ~FilePin() {
#ifdef _WIN32
        if(file_!=INVALID_HANDLE_VALUE) CloseHandle(file_);
#endif
    }
    FilePin(const FilePin&)=delete;FilePin& operator=(const FilePin&)=delete;
    const std::string& sha256() const {return hash_;}
    uint64_t bytes() const {return bytes_;}
    bool protected_read() const {return protected_&&!hash_.empty();}
};
struct LoadedModel {
    uint32_t kind=0;
    bool basePinned=false,auxiliaryPinned=false;
    uint64_t baseBytes=0,auxiliaryBytes=0;
    std::string baseSha,auxiliarySha;
};
}
