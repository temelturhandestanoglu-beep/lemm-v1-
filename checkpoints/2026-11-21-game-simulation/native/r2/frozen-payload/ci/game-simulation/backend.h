#pragma once
#include "seams.h"
#include "Nvngx_Daniel.h"
#include <map>
#include <string>
#include <variant>
#include <stdexcept>

using Microsoft::WRL::ComPtr;
using Result = NVSDK_NGX_Result;
constexpr auto Success = NVSDK_NGX_Result_Success;
void Require(bool ok, const char* reason);
void Hr(HRESULT result, const char* operation);
uintptr_t Identity(IUnknown* value);

class Parameters final : public NVSDK_NGX_Parameter {
    using Value = std::variant<unsigned long long, float, double, unsigned, int,
                               ID3D11Resource*, ID3D12Resource*, void*>;
    std::map<std::string, Value> values;
public:
#define PARAM(Type) \
    void Set(const char* key, Type value) override { values.insert_or_assign(key, value); } \
    Result Get(const char* key, Type* value) const override { \
        auto it = values.find(key); \
        if (it == values.end()) return NVSDK_NGX_Result_FAIL_MissingInput; \
        const auto* typed = std::get_if<Type>(&it->second); \
        if (!typed) return NVSDK_NGX_Result_FAIL_UnsupportedParameter; \
        *value = *typed; return Success; }
    PARAM(unsigned long long)
    PARAM(float)
    PARAM(double)
    PARAM(unsigned)
    PARAM(int)
    PARAM(ID3D11Resource*)
    PARAM(ID3D12Resource*)
    PARAM(void*)
#undef PARAM
    void Reset() override { values.clear(); }
};

class PresentationGate {
    unsigned generation = 1, acceptedGeneration = 0;
public:
    unsigned Generation() const { return generation; }
    bool Ready() const { return acceptedGeneration == generation; }
    void Resized() { ++generation; }
    void Observe(unsigned submitted, const ObservedEndpoint& endpoint, unsigned priorCalls)
    {
        if (submitted == generation && endpoint.calls == priorCalls + 1 &&
            !(endpoint.lastFlags & DXGI_PRESENT_TEST) && endpoint.lastResult == S_OK)
            acceptedGeneration = submitted;
    }
};

struct Context {
    PresentationGate gate;
    CallerGetDevice getDevice = nullptr;
    IDXGISwapChain3* chain = nullptr;
    ID3D12CommandQueue* queue = nullptr;
    ID3D12Resource* source = nullptr;
    ID3D12GraphicsCommandList* list = nullptr;
    D3D12_CPU_DESCRIPTOR_HANDLE targetRtv{};
    char label = 'A';
    bool inject = false;
};

struct Receipt {
    unsigned frame{}, slot{}, count{}, width{}, height{}, generation{};
    uintptr_t source{}, target{}, queue{}, list{}, handle{};
};
extern Receipt lastPacket;
extern unsigned backendCalls;
D3D12_RESOURCE_BARRIER Transition(ID3D12Resource*, D3D12_RESOURCE_STATES, D3D12_RESOURCE_STATES);
void Clear(ID3D12GraphicsCommandList*, D3D12_CPU_DESCRIPTOR_HANDLE, unsigned, unsigned, unsigned,
           const D3D12_RECT* = nullptr);
void ScenePosition(unsigned frame, int slot, unsigned width, unsigned height, LONG& x, LONG& y);
void RenderSource(ID3D12GraphicsCommandList*, D3D12_CPU_DESCRIPTOR_HANDLE,
                  unsigned frame, unsigned generation, char chain, unsigned width, unsigned height);
