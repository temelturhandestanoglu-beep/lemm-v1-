#pragma once
#include <low_latency/ProducerFrameRoleDxgi.h>
#include "Logger.h"
#include <cstring>

// The packaged sl.dlss_g native-attempt helper receives the selected Frame
// record, including the role assigned alongside its actual output resource.
// The normal submission and fullscreen-recovery retry call this helper
// separately. Neither batch position nor the host frame counter is a role.
namespace DlssgFrameRoleHook
{
using PresentFn=std::int32_t (*)(void*,void*,void*,const void*,std::int32_t,void*);
inline PresentFn original=nullptr;
inline HMODULE retained=nullptr;
inline std::mutex installMutex;

inline std::int32_t Observe(void* context,void* backend,void* state,const void* frame,
                            std::int32_t subframe,void* parameters)
{
    // Source lookup crosses an external COM boundary. Mask any outer receipt
    // before GetPrivateData can reenter a native presentation path.
    ProducerFrameRole::Scope mask(ProducerFrameRole::Provider::Dlssg,{},false);
    ProducerFrameRole::Source source{};
    std::uint8_t role=0xff;
    if(context && frame)
    {
        std::uint32_t api=0;
        std::memcpy(&api,static_cast<const unsigned char*>(context)+0x4350,sizeof(api));
        // The same private helper also serves Vulkan. Only eD3D12 (1) has a
        // raw IDXGISwapChain at this field; never dereference a Vulkan handle.
        if(api==1)
        {
            const void* output=nullptr;
            std::memcpy(&output,frame,sizeof(output));
            std::memcpy(&role,static_cast<const unsigned char*>(frame)+0xb8,sizeof(role));
            if(output && role<=1)
            {
                IDXGISwapChain* chain=nullptr;
                std::memcpy(&chain,static_cast<const unsigned char*>(context)+0x4180,sizeof(chain));
                if(chain) source=ProducerFrameRole::ReadSource(chain);
            }
        }
    }
    // Even an invalid observation masks an outer scope. Take() is one-use,
    // thread-local and requires the same swapchain identity and generation.
    ProducerFrameRole::Scope scope(ProducerFrameRole::Provider::Dlssg,source,role==1);
    return original(context,backend,state,frame,subframe,parameters);
}

inline bool Install(HMODULE module)
{
    std::scoped_lock lock(installMutex);
    if(retained) return retained==module;
    constexpr DWORD rva=0x486a0;
    if(!ProducerFrameRole::VerifyCode(module,637056,
        "3ed9538df724993bea8a050195a6a78b9c8c8a566d5b05ade477aab3c390e90f",
        0x9d000,0x6ac513f6,rva,0x197,
        "a9920e9db0a43cdb2dbf7c075bf19d0d4158075972e5fe29ba7d090e31113cea"))
    {
        LOG_WARN("FG-ROLE DLSSG producer ABI unavailable; output roles will not be guessed");
        return false;
    }
    HMODULE owned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                           reinterpret_cast<LPCWSTR>(module),&owned)) return false;
    original=reinterpret_cast<PresentFn>(reinterpret_cast<unsigned char*>(module)+rva);
    if(!ProducerFrameRole::Attach(original,Observe))
    {
        original=nullptr;
        FreeLibrary(owned);
        LOG_WARN("FG-ROLE DLSSG producer hook transaction failed");
        return false;
    }
    retained=owned;
    LOG_INFO("FG-ROLE DLSSG per-output role observer installed for verified packaged Streamline");
    return true;
}
}
