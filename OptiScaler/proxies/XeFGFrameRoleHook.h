#pragma once
#include <low_latency/ProducerFrameRoleDxgi.h>
#include "Logger.h"

// libxess_fg 1.3.1.78: the function which publishes PresentMon's actual
// Original/Intel_XEFG type then calls Present1 on ctx+0x18. Hook its native
// body, not the separately patched MFG/pacing thunk at 0x25c0.
namespace XeFGFrameRoleHook
{
using PresentFn=std::int32_t (*)(void*,std::uint32_t,std::uint32_t,std::uint64_t,void*,void*,std::uint64_t);
inline PresentFn original=nullptr;
inline HMODULE retained=nullptr;
inline std::mutex installMutex;

inline std::int32_t Observe(void* context,std::uint32_t sync,std::uint32_t flags,std::uint64_t frame,
                            void* parameters,void* admitted,std::uint64_t generated)
{
    // Metadata is COM and may re-enter presentation. Mask any outer producer
    // before that callback boundary, then publish this call's own observation.
    ProducerFrameRole::Scope lookup(ProducerFrameRole::Provider::XeFG,{},false);
    IDXGISwapChain* chain=nullptr;
    std::uint64_t admission=0;
    if(admitted) std::memcpy(&admission,admitted,sizeof(admission));
    // The native function returns before touching its swapchain when this
    // admission is empty. A closed/retired record must not add a COM access.
    if(context && admission) std::memcpy(&chain,static_cast<const unsigned char*>(context)+0x18,sizeof(chain));
    const auto source=chain?ProducerFrameRole::ReadSource(chain):ProducerFrameRole::Source{};
    // The inspected ABI consumes only the low byte. Other values do not create
    // evidence. The original function still receives every argument unchanged.
    const auto role=static_cast<std::uint8_t>(generated);
    ProducerFrameRole::Scope scope(ProducerFrameRole::Provider::XeFG,
                                   role<=1?source:ProducerFrameRole::Source{},role==1);
    return original(context,sync,flags,frame,parameters,admitted,generated);
}

inline bool Install(HMODULE module)
{
    std::scoped_lock lock(installMutex);
    if(retained) return retained==module;
    constexpr DWORD rva=0x21f730;
    if(!ProducerFrameRole::VerifyCode(module,22957432,
        "ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27",
        0x15ed000,0x69cb0f4d,rva,0x284,
        "52686e22c2ba7356e9d50f0dfffd0aed1a49608a7b0c8479b4a5146daefbdb25"))
    {
        LOG_WARN("FG-ROLE XeFG producer ABI unavailable; output roles will not be guessed");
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
        LOG_WARN("FG-ROLE XeFG producer hook transaction failed");
        return false;
    }
    // The process-wide detour and its trampoline retain their exact module.
    retained=owned;
    LOG_INFO("FG-ROLE XeFG per-output role observer installed for verified 1.3.1.78");
    return true;
}
}
