
#define main original_fixture_main
#define FSR_HOOK_FIXTURE_ONLY
#include "0682aaf-fsr_hook_status/fsr-hook-status.cpp"
#undef main
struct FfxModule {
    HMODULE dll = nullptr;
    Function Configure=nullptr, CreateContext=nullptr, DestroyContext=nullptr, Dispatch=nullptr, Query=nullptr;
};
using PfnFfxConfigure=Function;
using PfnFfxCreateContext=Function;
using PfnFfxDestroyContext=Function;
using PfnFfxDispatch=Function;
using PfnFfxQuery=Function;
void ffxConfigure_Dx12() {}
void ffxCreateContext_Dx12() {}
void ffxDestroyContext_Dx12() {}
void ffxDispatch_Dx12() {}
void ffxQuery_Dx12() {}
struct Config {
    struct {bool value_or_default() const { return true; }} EnableFfxInputs;
    static Config* Instance() {static Config cfg; return &cfg;}
};
    static void TryInstallFfxModuleHooksDx12(FfxModule& proxyModule)
    {
        if (proxyModule.dll != nullptr && proxyModule.Configure == nullptr)
        {
            // Get addresses of module functions
            proxyModule.Configure =
                (PfnFfxConfigure) KernelBaseProxy::GetProcAddress_()(proxyModule.dll, "ffxConfigure");
            proxyModule.CreateContext =
                (PfnFfxCreateContext) KernelBaseProxy::GetProcAddress_()(proxyModule.dll, "ffxCreateContext");
            proxyModule.DestroyContext =
                (PfnFfxDestroyContext) KernelBaseProxy::GetProcAddress_()(proxyModule.dll, "ffxDestroyContext");
            proxyModule.Dispatch = (PfnFfxDispatch) KernelBaseProxy::GetProcAddress_()(proxyModule.dll, "ffxDispatch");
            proxyModule.Query = (PfnFfxQuery) KernelBaseProxy::GetProcAddress_()(proxyModule.dll, "ffxQuery");

            if (Config::Instance()->EnableFfxInputs.value_or_default() && proxyModule.CreateContext != nullptr)
            {
                DetourTransactionBegin();
                DetourUpdateThread(GetCurrentThread());

                // Detour module functions to FfxApi_Proxy switchboard
                if (proxyModule.Configure != nullptr)
                    DetourAttach(&(PVOID&) proxyModule.Configure, ffxConfigure_Dx12);

                if (proxyModule.CreateContext != nullptr)
                    DetourAttach(&(PVOID&) proxyModule.CreateContext, ffxCreateContext_Dx12);

                if (proxyModule.DestroyContext != nullptr)
                    DetourAttach(&(PVOID&) proxyModule.DestroyContext, ffxDestroyContext_Dx12);

                if (proxyModule.Dispatch != nullptr)
                    DetourAttach(&(PVOID&) proxyModule.Dispatch, ffxDispatch_Dx12);

                if (proxyModule.Query != nullptr)
                    DetourAttach(&(PVOID&) proxyModule.Query, ffxQuery_Dx12);

                if (DetourTransactionCommit() == NO_ERROR)
                    State::Instance().fsrHooks = true;
            }
        }
    }
int main() {
    const Module module{"ffxCreateContext",Fsr3Create};
    FfxModule proxy; proxy.dll=&module;
    failCommit=true;
    TryInstallFfxModuleHooksDx12(proxy);
    Require(commitCalls==1 && lastTargetCount==1 && installedTargets.empty(),"unexpected transaction");
    std::printf("during-failed-commit=%d after-failed-commit=%d installed=%zu\n",detectedAtCommit,State::Instance().fsrHooks,installedTargets.size());
    failCommit=false;
    fsr2.hook(&emptyModule);
    Require(commitCalls==2 && lastTargetCount==0 && installedTargets.empty(),"unexpected later transaction");
    RequireDetection(false,"after failed FFX proxy and empty FSR2");
}
