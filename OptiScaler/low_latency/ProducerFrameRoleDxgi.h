#pragma once
#include "ProducerFrameRole.h"
#include <dlssnr/backend/LegacyFrameSource.h>
#include <dlssnr/backend/NrCheckedAsset.h>
#include <misc/CheckedHookTransaction.h>
#include <detours/detours.h>
#include <array>
#include <cstring>
#include <mutex>
#include <string_view>

namespace ProducerFrameRole
{
inline Source ReadSource(IDXGISwapChain* chain)
{
    const auto stamp=DlssNr::LegacyFrame::SwapchainSource(chain);
    return {stamp.identity,stamp.generation};
}

// Private producer ABIs are enabled only for the delivered, inspected binary.
// Verify both the immutable file and the still-unmodified mapped function; an
// unrelated DLL, a different build, or an earlier detour is not this contract.
inline bool CodeHash(const unsigned char* bytes,ULONG size,std::string_view expected)
{
    if(!bytes || !size || expected.size()!=64) return false;
    BCRYPT_ALG_HANDLE algorithm=nullptr;
    BCRYPT_HASH_HANDLE hash=nullptr;
    if(BCryptOpenAlgorithmProvider(&algorithm,BCRYPT_SHA256_ALGORITHM,nullptr,0)<0) return false;
    auto result=BCryptCreateHash(algorithm,&hash,nullptr,0,nullptr,0,0);
    std::array<unsigned char,32> digest{};
    if(result>=0) result=BCryptHashData(hash,const_cast<PUCHAR>(bytes),size,0);
    if(result>=0) result=BCryptFinishHash(hash,digest.data(),static_cast<ULONG>(digest.size()),0);
    if(hash) BCryptDestroyHash(hash);
    BCryptCloseAlgorithmProvider(algorithm,0);
    if(result<0) return false;
    static constexpr char hex[]="0123456789abcdef";
    for(size_t i=0;i<digest.size();++i)
        if(expected[2*i]!=hex[digest[i]>>4] || expected[2*i+1]!=hex[digest[i]&15]) return false;
    return true;
}

inline bool VerifyCode(HMODULE module,std::uint64_t fileBytes,std::string_view fileHash,
                       DWORD imageSize,DWORD stamp,DWORD rva,ULONG bytes,std::string_view codeHash)
{
    if(!module || rva>imageSize || bytes>imageSize-rva) return false;
    const auto* base=reinterpret_cast<const unsigned char*>(module);
    const auto* dos=reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if(dos->e_magic!=IMAGE_DOS_SIGNATURE || dos->e_lfanew<=0 ||
       static_cast<DWORD>(dos->e_lfanew)>imageSize-sizeof(IMAGE_NT_HEADERS64)) return false;
    const auto* nt=reinterpret_cast<const IMAGE_NT_HEADERS64*>(base+dos->e_lfanew);
    if(nt->Signature!=IMAGE_NT_SIGNATURE || nt->FileHeader.Machine!=IMAGE_FILE_MACHINE_AMD64 ||
       nt->OptionalHeader.Magic!=IMAGE_NT_OPTIONAL_HDR64_MAGIC ||
       nt->OptionalHeader.SizeOfImage!=imageSize || nt->FileHeader.TimeDateStamp!=stamp) return false;
    wchar_t name[32768]{};
    const DWORD length=GetModuleFileNameW(module,name,static_cast<DWORD>(std::size(name)));
    if(!length || length>=std::size(name)) return false;
    DlssNr::Backend::CheckedAsset file;
    return file.Open(std::filesystem::path(name),fileBytes,fileHash) && CodeHash(base+rva,bytes,codeHash);
}

template<class Function,class Detour>
inline bool Attach(Function& original,Detour detour)
{
    const auto result=HookSafety::CheckedTransaction(
        []{return DetourTransactionBegin();},[]{return DetourUpdateThread(GetCurrentThread());},
        [&]{return DetourAttach(reinterpret_cast<PVOID*>(&original),reinterpret_cast<PVOID>(detour));},
        []{return DetourTransactionCommit();},[]{return DetourTransactionAbort();});
    return result==NO_ERROR;
}
}
