#pragma once
#include <cstdint>
// ABI 1 from the exact 0.10 official stub, also retained in DanielHostContract.h.
// No private callback slots or RVAs are called by this probe.
struct NeuralHubHostArgs {
    std::uint32_t size=80,abi=1;
    const wchar_t *storeDirectory=nullptr,*runtimeDirectory=nullptr,*dataDirectory=nullptr;
    const wchar_t *iniPath=nullptr,*logPath=nullptr,*gameDirectory=nullptr,*gameId=nullptr;
    const char *loaderName="version",*loaderVersion="v0.10.0-pre.1";
};
static_assert(sizeof(NeuralHubHostArgs)==80);
using NeuralHubHostAbiFn=std::uint32_t(*)();
using NeuralHubHostVersionFn=const char*(*)();
using NeuralHubHostStartFn=int(*)(const NeuralHubHostArgs*);

