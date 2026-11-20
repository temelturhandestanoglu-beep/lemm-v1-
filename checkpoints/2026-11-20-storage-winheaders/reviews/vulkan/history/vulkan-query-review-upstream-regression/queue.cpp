#include <iostream>
#include <stdexcept>
#include <string>
#include <type_traits>
#define LOG_DEBUG(...) ((void)0)
#define LOG_INFO(...) ((void)0)
using HRESULT=int;
constexpr HRESULT S_OK=0;
struct IID { unsigned Data1=0; };
constexpr IID Native {90};
HRESULT IIDFromString(const wchar_t*,IID* value) { *value=Native; return S_OK; }
struct ID3D12Device; struct ID3D11Device; struct ID3D12CommandQueue;
template<class T> constexpr IID Interface() {
    if constexpr(std::is_same_v<T,ID3D11Device>) return {11};
    if constexpr(std::is_same_v<T,ID3D12CommandQueue>) return {12};
    return {13};
}
#define IID_PPV_ARGS(p) Interface<std::remove_pointer_t<std::remove_reference_t<decltype(*(p))>>>(),reinterpret_cast<void**>(p)
#define SAFE_RELEASE(p) do { if(p) { (p)->Release(); (p)=nullptr; } } while(false)
#define FAILED(hr) ((hr)<0)
struct IUnknown {
    unsigned refs=1;
    virtual HRESULT QueryInterface(IID,void**) { return -1; }
    void AddRef() { ++refs; }
    void Release() { if(refs<=1) throw std::runtime_error("released borrowed COM reference"); --refs; }
    virtual ~IUnknown()=default;
};
struct ID3D12Device: IUnknown {};
struct ID3D11Device: IUnknown {
    HRESULT QueryInterface(IID id,void** out) override {
        if(id.Data1!=11) return -1;
        AddRef(); *out=this; return S_OK;
    }
};
struct ID3D12CommandQueue: IUnknown {
    ID3D12Device* device=nullptr;
    ID3D12CommandQueue* original=nullptr;
    bool failDevice=false;
    HRESULT QueryInterface(IID id,void** out) override {
        if(id.Data1==12) { AddRef(); *out=this; return S_OK; }
        if(id.Data1==Native.Data1 && original) { original->AddRef(); *out=original; return S_OK; }
        return -1;
    }
    HRESULT GetDevice(IID,void** out) {
        if(failDevice) return -1;
        device->AddRef(); *out=device; return S_OK;
    }
};
struct Tearoff: IUnknown {
    ID3D12CommandQueue* queue=nullptr;
    IUnknown* originalIdentity=nullptr;
    HRESULT QueryInterface(IID id,void** out) override {
        if(id.Data1==12) { queue->AddRef(); *out=queue; return S_OK; }
        if(id.Data1==Native.Data1) { originalIdentity->AddRef(); *out=originalIdentity; return S_OK; }
        return -1;
    }
};
static IID streamlineRiid;
static bool CheckForRealObject(std::string functionName, IUnknown* pObject, IUnknown** ppRealObject)
{
    if (streamlineRiid.Data1 == 0)
    {
        auto iidResult = IIDFromString(L"{ADEC44E2-61F0-45C3-AD9F-1B37379284FF}", &streamlineRiid);

        if (iidResult != S_OK)
            return false;
    }

    auto qResult = pObject->QueryInterface(streamlineRiid, (void**) ppRealObject);

    if (qResult == S_OK && *ppRealObject != nullptr)
    {
        LOG_INFO("{} Streamline proxy found!", functionName);
        // The caller owns this QI reference across old-renderer retirement.
        return true;
    }

    return false;
}
static bool _dx11Device=false,_dx12Device=false,refuseRetirement=false;
static ID3D12Device* capturedDevice=nullptr;
static IUnknown* capturedQueue=nullptr;
static bool capturedDx11=false;
static unsigned prepareCalls=0;
static HRESULT PrepareMenuRendererChange(ID3D12CommandQueue* queue,ID3D12Device* device,int,void*) {
    ++prepareCalls;
    if(refuseRetirement) return -1;
    capturedQueue=queue; capturedDevice=device;
    return S_OK;
}
static void Capture(IUnknown* pDevice) {
    struct { const char* stage=nullptr; } overlayStage;
    int hWnd=1; void* nativeOwner=reinterpret_cast<void*>(0x10);
    ID3D12CommandQueue* cq = nullptr;
    ID3D11Device* device = nullptr;
    ID3D12Device* device12 = nullptr;
    IUnknown* candidateQueue = nullptr;

    // Discover locally: changing the captured queue or HWND first would lose the
    // old generation's completion timeline and backend context.
    if (pDevice->QueryInterface(IID_PPV_ARGS(&device)) == S_OK)
    {
        if (!_dx11Device)
            LOG_DEBUG("D3D11Device captured");
    }
    else if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) == S_OK)
    {
        if (!_dx12Device)
            LOG_DEBUG("D3D12CommandQueue captured");

        // pDevice can be another interface on the same COM object (Optimus).
        if (!CheckForRealObject(__FUNCTION__, cq, &candidateQueue))
        {
            candidateQueue = cq;
            candidateQueue->AddRef();
        }

        if (((ID3D12CommandQueue*) candidateQueue)->GetDevice(IID_PPV_ARGS(&device12)) == S_OK)
        {
            if (!_dx12Device)
                LOG_DEBUG("D3D12Device captured");
        }
    }

    if (device == nullptr && device12 == nullptr)
    {
        SAFE_RELEASE(candidateQueue);
        SAFE_RELEASE(cq);
        return;
    }

    overlayStage.stage = "stopped: renderer change refused (previous menu work not retired)";
    const HRESULT rendererChange = PrepareMenuRendererChange(
        device12 != nullptr ? (ID3D12CommandQueue*) candidateQueue : nullptr, device12, hWnd, nativeOwner);
    if (FAILED(rendererChange))
    {
        SAFE_RELEASE(candidateQueue);
        SAFE_RELEASE(cq);
        SAFE_RELEASE(device);
        SAFE_RELEASE(device12);
        return;
    }


    capturedDx11=device!=nullptr;
    SAFE_RELEASE(candidateQueue); SAFE_RELEASE(cq); SAFE_RELEASE(device); SAFE_RELEASE(device12);
    (void)overlayStage;
}
static void Check(bool ok,const char* why) { if(!ok) throw std::runtime_error(why); }
int main(int argc,char** argv) {
    try {
        Check(argc==2,"case required"); const std::string name=argv[1];
        ID3D12Device correctDevice,otherDevice;
        ID3D12CommandQueue native,proxy,unrelated;
        native.device=&correctDevice; proxy.device=&correctDevice; unrelated.device=&otherDevice;
        proxy.original=&native;
        Tearoff front; front.queue=&proxy; front.originalIdentity=&unrelated;
        ID3D11Device dx11;
        if(name=="direct") Capture(&native);
        else if(name=="proxy") Capture(&proxy);
        else if(name=="dx11") Capture(&dx11);
        else if(name=="tearoff") Capture(&front);
        else if(name=="retirement-refused") { refuseRetirement=true; Capture(&proxy); }
        else if(name=="get-device-failed") { native.failDevice=true; Capture(&proxy); }
        else throw std::runtime_error("unknown case");
        if(name=="retirement-refused" || name=="get-device-failed") {
            Check(capturedQueue==nullptr && capturedDevice==nullptr,"failed capture published renderer state");
            Check(prepareCalls==(name=="retirement-refused"?1u:0u),"failed capture crossed retirement boundary");
        } else if(name=="dx11") Check(capturedDx11 && capturedQueue==nullptr,"D3D11 path changed");
        else Check(capturedDevice==&correctDevice && capturedQueue==&native,"queue interface unwrap captured unrelated renderer");
        Check(correctDevice.refs==1 && otherDevice.refs==1 && native.refs==1 && proxy.refs==1 &&
              unrelated.refs==1 && front.refs==1 && dx11.refs==1,"capture/refusal COM references are unbalanced");
        std::cout<<"PASS "<<name<<'\n';
    } catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
