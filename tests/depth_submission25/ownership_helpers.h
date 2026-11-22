#pragma once
// Test observers only. No production ownership or retirement decision is replaced.
#include <detours/detours.h>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <map>
#include <mutex>
#include <sstream>

namespace NativeEvidence {
inline std::string Escape(const std::string& value) {
    std::string result;
    for(unsigned char c:value) {
        if(c=='"' || c=='\\') { result+='\\'; result+=char(c); }
        else if(c=='\n') result+="\\n";
        else if(c=='\r') result+="\\r";
        else if(c=='\t') result+="\\t";
        else if(c>=32) result+=char(c);
    }
    return result;
}
inline std::string Id(IUnknown* value) {
    auto identity=Dx12SceneDepth::Identity(value);
    return std::to_string(reinterpret_cast<uintptr_t>(identity.Get()));
}
inline std::string Address(const void* value) { return std::to_string(reinterpret_cast<uintptr_t>(value)); }
inline std::string Number(UINT64 value) { return std::to_string(value); }
inline std::string Float(float value) { std::ostringstream s;s<<std::setprecision(9)<<value;return s.str(); }
struct Journal {
    std::mutex mutex;
    std::filesystem::path directory;
    std::ofstream stream;
    std::string label,phase="setup";
    UINT64 sequence=0;
    unsigned dumps=0;
    unsigned debugErrors=UINT_MAX;
    void Begin(const std::string& name,const std::filesystem::path& path) {
        label=name;directory=path;std::filesystem::create_directories(path);
        stream.open(directory/(label+".events.jsonl"),std::ios::trunc);
        Require(bool(stream),"open event journal");
        Event("begin",{{"case",label},{"schema","3"},{"full_product_hooks","false"},
                       {"native_resources","true"},{"controlled_signal_fault","true"}});
    }
    void Event(const char* kind,std::initializer_list<std::pair<std::string,std::string>> fields={}) {
        std::lock_guard guard(mutex);
        stream<<"{\"seq\":"<<++sequence<<",\"event\":\""<<Escape(kind)<<"\",\"phase\":\""<<Escape(phase)<<'"';
        for(const auto& f:fields) stream<<",\""<<Escape(f.first)<<"\":\""<<Escape(f.second)<<'"';
        stream<<"}\n";stream.flush();
    }
    std::string Dump(const void* bytes,size_t size) {
        const auto name=label+"-readback-"+std::to_string(++dumps)+".bin";
        std::ofstream file(directory/name,std::ios::binary);file.write(static_cast<const char*>(bytes),size);
        Require(bool(file),"write raw readback");return name;
    }
    void Finish(bool passed,unsigned errors,const std::string& error={}) {
        Event("end",{{"passed",passed?"true":"false"},{"debug_errors",Number(errors)},{"error",error}});
        std::ofstream file(directory/(label+".receipt.json"));
        file<<"{\"schema\":3,\"case\":\""<<Escape(label)<<"\",\"passed\":"<<(passed?"true":"false")
            <<",\"debug_errors\":"<<errors<<",\"events\":"<<sequence<<",\"readbacks\":"<<dumps
            <<",\"native_gpu\":true,\"full_product_hooks\":false,\"error\":\""<<Escape(error)<<"\"}\n";
    }
};
inline Journal journal;
struct Phase {
    std::string previous;
    explicit Phase(const char* name):previous(journal.phase) {journal.phase=name;journal.Event("phase");}
    ~Phase(){journal.phase=previous;}
};

struct WitnessState { std::atomic<unsigned> destroyed{}; std::string name; };
struct Witness : IUnknown {
    std::atomic<ULONG> refs{1};
    std::shared_ptr<WitnessState> state;
    explicit Witness(std::shared_ptr<WitnessState> s):state(std::move(s)){}
    ~Witness(){++state->destroyed;journal.Event("destroy",{{"object",state->name},{"count",Number(state->destroyed.load())}});}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid,void** out) override {
        if(!out)return E_POINTER;*out=nullptr;if(iid!=IID_IUnknown)return E_NOINTERFACE;*out=this;AddRef();return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override{return ++refs;}
    ULONG STDMETHODCALLTYPE Release() override{const auto left=--refs;if(!left)delete this;return left;}
};
inline constexpr GUID WitnessKey={0x82672237,0x30dd,0x494e,{0x91,0x2a,0x81,0x90,0x29,0x31,0x71,0xc3}};
inline std::shared_ptr<WitnessState> Watch(ID3D12Object* object,const char* name) {
    auto state=std::make_shared<WitnessState>();state->name=name;
    auto* observer=new Witness(state);
    const auto hr=object->SetPrivateDataInterface(WitnessKey,observer);observer->Release();Ok(hr,"attach lifetime witness");
    journal.Event("watch",{{"object",name},{"identity",Id(object)}});return state;
}

// A real native queue remains the this-pointer. Only one selected Signal call
// is suppressed; all other calls use the actual Detours trampoline.
struct NativeHooks {
    using SignalFn=HRESULT(STDMETHODCALLTYPE*)(ID3D12CommandQueue*,ID3D12Fence*,UINT64);
    using ResetFn=HRESULT(STDMETHODCALLTYPE*)(ID3D12GraphicsCommandList*,ID3D12CommandAllocator*,ID3D12PipelineState*);
    inline static SignalFn signalOriginal=nullptr;
    inline static ResetFn resetOriginal=nullptr;
    inline static ID3D12CommandQueue* armedQueue=nullptr;
    inline static ID3D12Fence* armedFence=nullptr;
    inline static unsigned failuresLeft=0,failuresSeen=0;
    inline static Microsoft::WRL::ComPtr<ID3D12Fence> failedFence;
    inline static UINT64 failedValue=0;
    inline static std::string failedOwner;
    inline static Microsoft::WRL::ComPtr<ID3D12Fence> lastSignalFence;
    inline static UINT64 lastSignalValue=0;
    inline static std::string lastSignalOwner;
    inline static HRESULT lastSignalResult=S_OK;
    inline static std::map<uintptr_t,unsigned> resets;
    inline static unsigned signalCalls=0;
    bool installed=false;
    static HRESULT STDMETHODCALLTYPE Signal(ID3D12CommandQueue* queue,ID3D12Fence* fence,UINT64 value) {
        ++signalCalls;
        const bool inject=failuresLeft && queue==armedQueue && (!armedFence || armedFence==fence);
        HRESULT hr;
        if(inject) {
            --failuresLeft;++failuresSeen;failedFence=fence;failedValue=value;failedOwner=Id(queue);hr=E_FAIL;
        } else hr=signalOriginal(queue,fence,value);
        lastSignalFence=fence;lastSignalValue=value;lastSignalOwner=Id(queue);lastSignalResult=hr;
        journal.Event("signal",{{"queue",Id(queue)},{"fence",Id(fence)},{"value",Number(value)},
            {"hr",std::to_string(static_cast<int32_t>(hr))},{"injected",inject?"true":"false"},
            {"completed",Number(fence->GetCompletedValue())}});
        return hr;
    }
    static HRESULT STDMETHODCALLTYPE Reset(ID3D12GraphicsCommandList* list,ID3D12CommandAllocator* allocator,ID3D12PipelineState* pipeline) {
        ++resets[reinterpret_cast<uintptr_t>(list)];
        const auto hr=resetOriginal(list,allocator,pipeline);
        journal.Event("reset",{{"list",Id(list)},{"allocator",Id(allocator)},{"hr",std::to_string(static_cast<int32_t>(hr))}});
        return hr;
    }
    void Install(ID3D12CommandQueue* queue,ID3D12GraphicsCommandList* list) {
        signalOriginal=reinterpret_cast<SignalFn>((*reinterpret_cast<void***>(queue))[14]);
        resetOriginal=reinterpret_cast<ResetFn>((*reinterpret_cast<void***>(list))[10]);
        Require(DetourTransactionBegin()==NO_ERROR,"begin observer detours");
        Require(DetourUpdateThread(GetCurrentThread())==NO_ERROR,"observer detour thread");
        Require(DetourAttach(reinterpret_cast<PVOID*>(&signalOriginal),reinterpret_cast<PVOID>(&Signal))==NO_ERROR,"attach Signal observer");
        Require(DetourAttach(reinterpret_cast<PVOID*>(&resetOriginal),reinterpret_cast<PVOID>(&Reset))==NO_ERROR,"attach Reset observer");
        Require(DetourTransactionCommit()==NO_ERROR,"commit observer detours");installed=true;
    }
    static void FailNext(ID3D12CommandQueue* queue,ID3D12Fence* fence=nullptr) {
        Require(!failuresLeft,"unconsumed injected signal fault");
        armedQueue=queue;armedFence=fence;failuresLeft=1;
        journal.Event("arm_signal_failure",{{"queue",Id(queue)},{"fence",Id(fence)}});
    }
    static unsigned ResetCount(ID3D12GraphicsCommandList* list) {return resets[reinterpret_cast<uintptr_t>(list)];}
    ~NativeHooks() {
        if(!installed)return;
        failuresLeft=0;
        DetourTransactionBegin();DetourUpdateThread(GetCurrentThread());
        DetourDetach(reinterpret_cast<PVOID*>(&signalOriginal),reinterpret_cast<PVOID>(&Signal));
        DetourDetach(reinterpret_cast<PVOID*>(&resetOriginal),reinterpret_cast<PVOID>(&Reset));
        DetourTransactionCommit();failedFence.Reset();lastSignalFence.Reset();
    }
};
} // namespace NativeEvidence
