"""Exercise the production D3D12 recording lifetime against delayed, independent queue timelines."""
from pathlib import Path
import os
import subprocess
import tempfile

from swapchain_lifetime_140 import function, safe_release_macro

root = Path(__file__).resolve().parents[1]
header = 'OptiScaler/framegen/IFGFeature_Dx12.h'
source = 'OptiScaler/framegen/IFGFeature_Dx12.cpp'

fixture = r'''
#include <algorithm>
#include <array>
#include <cstdio>
#include <mutex>
#include <thread>
#include <memory>
#include <map>
#include "GpuRetirement.h"
#include "PresentDrawResources.h"
#define LOG_ERROR(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
// The shared registry/worker is covered by test_gpu_use_tracker103. This
// native-list fixture controls only its asynchronous release return boundary.
namespace FrameLifecycle::Dx12 {
struct Token{bool released=true;};using RecordingUse103=std::shared_ptr<Token>;
struct Registry{
    bool hold=false;std::map<std::uintptr_t,RecordingUse103> current;
    std::uint64_t Generation(std::uintptr_t){return 1;}
    RecordingUse103 CaptureRecording(std::uintptr_t list,std::uint64_t){
        auto& token=current[list];if(!token)token=std::make_shared<Token>(Token{!hold});return token;
    }
    bool NativeReleasesComplete(const RecordingUse103& token){return !token || token->released;}
    void Collect(){}
    void Reset(std::uintptr_t list){current.erase(list);}
};
Registry& Uses(){static Registry value;return value;}
}
struct Alloc : IUnknown {
    int resets = 0;
    bool pending = false, fail = false;
    HRESULT Reset(){ assert(!pending); ++resets; return fail ? E_FAIL : S_OK; }
};
using ID3D12CommandAllocator=Alloc;
struct ID3D12GraphicsCommandList : IUnknown {
    Alloc* allocator = nullptr;
    int closes = 0, resets = 0;
    bool open = false, closeFails = false, resetFails = false;
    HRESULT Reset(Alloc* a, void*){
        assert(!open); ++resets; allocator = a; open = !resetFails;
        if(open)FrameLifecycle::Dx12::Uses().Reset(reinterpret_cast<std::uintptr_t>(this));
        return open ? S_OK : E_FAIL;
    }
    HRESULT Close(){ assert(open); open = false; ++closes; return closeFails ? E_FAIL : S_OK; }
};
using ID3D12CommandList = ID3D12GraphicsCommandList;
struct Queue : ID3D12CommandQueue {
    int executes=0; Alloc* last=nullptr;
    Queue(): ID3D12CommandQueue(nullptr){ complete=false; }
    void ExecuteCommandLists(UINT count, ID3D12CommandList** lists){
        assert(count==1 && !lists[0]->open); ++executes; last=lists[0]->allocator; last->pending=true;
    }
};
struct State{
    ID3D12Device* currentD3D12Device=nullptr;
    static State& Instance(){static State s; return s;}
};
struct IFGFeature_Dx12{
    PresentDrawResources _scDrawResources[4];
    std::mutex _scRecordingMutex; bool _scSlotUnavailable[4]{},_uiCommandListResetted[4]{};
    ID3D12GraphicsCommandList* _scCommandList[4]{}, *_uiCommandList[4]{};
    Alloc* _scCommandAllocator[4]{}, *_uiCommandAllocator[4]{};
    ID3D12Fence* _scFences[4]{},*_uiFence=nullptr; HANDLE _uiFenceEvent=nullptr;
    UINT64 _scAllocatorFenceValues[4]{}, _uiAllocatorFenceValues[4]{}, _uiFenceValue=0;
    std::vector<FrameLifecycle::Dx12::RecordingUse103> _scRetiredRecordings103[4],_uiRetiredRecordings103[4];
    bool _scEmptyRecording103[4]{},_uiEmptyRecording103[4]{},_uiSlotUnavailable103[4]{};
    ID3D12Device* _device=nullptr; Queue game,*_gameCommandQueue=&game;
    void CreateObjects(ID3D12Device*){}
    void ReleasePresentCommandLists();
    bool RecoverSCSignal(UINT);
    bool WaitForUIAllocator(UINT);
    bool PrepareForResize103();
    bool SubmitUICommandList(UINT);
    bool OwnedRecordingRoom103(std::vector<FrameLifecycle::Dx12::RecordingUse103>&);
    bool EndOwnedRecording103(ID3D12GraphicsCommandList*,Alloc*,std::vector<FrameLifecycle::Dx12::RecordingUse103>&);
    ID3D12CommandQueue* _scUnsignaledQueues[4]{};
    IFGFeature_Dx12(){
        for(int i=0;i<4;++i){
            _scCommandList[i]=new ID3D12GraphicsCommandList;
            _scCommandAllocator[i]=new Alloc; _scFences[i]=new ID3D12Fence;
        }
    }
    ~IFGFeature_Dx12(){ReleasePresentCommandLists();}
    RECORDING
};
'''
driver = r'''
using Recording=IFGFeature_Dx12::SCRecording;

void postsubmit_ends_only_owned_replay()
{
    IFGFeature_Dx12 f;
    {Recording r(f,0);assert(r.Get());assert(r.Submit());}
    assert(f._scCommandList[0]->resets==2 && f._scCommandList[0]->closes==2);
    assert(f._scCommandAllocator[0]->resets==1 && f._scCommandAllocator[0]->pending);
    f._uiFence=new ID3D12Fence;f._uiCommandList[0]=new ID3D12GraphicsCommandList;
    f._uiCommandAllocator[0]=new Alloc;f._uiCommandList[0]->allocator=f._uiCommandAllocator[0];
    f._uiCommandList[0]->open=true;f._uiCommandListResetted[0]=true;
    assert(f.SubmitUICommandList(0));
    assert(f._uiCommandList[0]->resets==1 && f._uiCommandList[0]->closes==2);
    assert(f._uiCommandAllocator[0]->resets==0 && f._uiCommandAllocator[0]->pending);
    f._scFences[0]->value=1;f._uiFence->value=1;
    f._scCommandAllocator[0]->pending=false;f._uiCommandAllocator[0]->pending=false;
    std::puts("postsubmit=owned-list-reset-close allocator-reset-while-executing=0 replay-ring-delay=0");
}

void ring_and_teardown()
{
    IFGFeature_Dx12 f;
    int waits=0; onWait=[&]{++waits;};
    { Recording empty(f, 0); assert(empty.Submit()); }
    assert(f.game.executes==0 && f.game.signals==0);
    for(UINT i=0;i<4;++i){
        Recording record(f, 0); UINT physical=99;
        assert(record.Get(&physical)==f._scCommandList[i] && physical==i);
        assert(record.Get()==f._scCommandList[i] && f._scCommandAllocator[i]->resets==1);
        if (i==0){
            std::thread contender([&]{ Recording other(f,1); assert(!other.Get()); });
            contender.join();
        }
        assert(record.Submit() && record.Submit());
        assert(f.game.executes==int(i+1) && f.game.signals==int(i+1));
    }
    { Recording busy(f,0); assert(!busy.Get()); }
    assert(waits==0);
    Queue secondQueue; f._gameCommandQueue=&secondQueue;
    f._scFences[2]->value=1; f._scCommandAllocator[2]->pending=false;
    { Recording select(f,0); UINT physical=99; assert(select.Get(&physical) && physical==2); assert(select.Submit()); }
    assert(secondQueue.executes==1 && f._scAllocatorFenceValues[2]==2 && f._scAllocatorFenceValues[0]==1);
    { Recording busy(f,0); assert(!busy.Get()); }
    std::array<ID3D12Fence*,4> held;
    for(int i=0;i<4;++i){held[i]=f._scFences[i];held[i]->AddRef();}
    f._uiFence=new ID3D12Fence; auto* uiFence=f._uiFence; uiFence->AddRef();
    f._uiFenceEvent=CreateEvent(nullptr,false,false,nullptr);
    f._uiCommandList[0]=new ID3D12GraphicsCommandList; f._uiCommandAllocator[0]=new Alloc;
    f._uiAllocatorFenceValues[0]=5; f._uiFenceValue=5;
    f.ReleasePresentCommandLists();
    assert(DeferredRelease::items.size()==5 && !f._uiFenceEvent && handles==1);
    assert(!f._uiCommandList[0] && !f._uiFence && !f._uiFenceValue);
    for(int i=0;i<4;++i)assert(!f._scFences[i] && !f._scCommandAllocator[i]);
    held[2]->value=1; uiFence->value=4; DeferredRelease::Collect();
    assert(DeferredRelease::items.size()==5 && handles==1);
    for(auto* fence:held) fence->value=2;
    uiFence->value=5; DeferredRelease::Collect();
    assert(DeferredRelease::items.empty() && handles==0);
    for(auto* fence:held){assert(fence->refs==1);fence->Release();}
    assert(uiFence->refs==1);uiFence->Release();
    onWait={}; f.ReleasePresentCommandLists();
    std::puts("ring=4 alternate=3 in_flight_resets=0 waits=0 repeated_get_resets=0 pending_retirements=5 released=5");
}

void four_busy_recover()
{
    IFGFeature_Dx12 f;
    std::array<IUnknown*,4> images;
    for (UINT i=0;i<4;++i){
        images[i]=new IUnknown;
        images[i]->AddRef(); // An observer plus the renderer's reference.
        Recording r(f,0);
        assert(r.Get()==f._scCommandList[i]);
        r.Resources().Keep(images[i]);
        assert(r.Submit());
        images[i]->Release(); // Renderer/alpha mode replaced immediately.
        assert(images[i]->refs==2);
    }
    for (int frame=0;frame<120;++frame){
        Recording r(f,0);assert(!r.Get());
        for(auto* image:images)assert(image->refs==2);
    }
    f._scFences[3]->value=1;f._scCommandAllocator[3]->pending=false;
    { Recording r(f,0);assert(r.Get()==f._scCommandList[3]);r.CancelEmpty(); }
    assert(images[3]->refs==1 && images[0]->refs==2 && f.game.executes==4);
    for(UINT i=0;i<4;++i)f._scFences[i]->value=1;
    f.ReleasePresentCommandLists();
    for(auto* image:images){assert(image->refs==1);image->Release();}
    std::puts("busy_presents=120 unproven_releases=0 resumed_after_one_completion=1");
}

void recover_failed_signal()
{
    IFGFeature_Dx12 f;
    f.game.signalResult=E_FAIL;
    { Recording r(f,0);assert(r.Get());assert(!r.Submit()); }
    Queue other;other.complete=true;f._gameCommandQueue=&other;
    // The original queue accepts the retry. It still has not completed the work.
    f.game.signalResult=S_OK;
    { Recording r(f,0);assert(r.Get()==f._scCommandList[1]);assert(r.Submit()); }
    assert(f.game.signals==2 && f.game.executes==1 && f.game.refs==1);
    assert(f._scFences[0]->value==0 && !f._scUnsignaledQueues[0]);
    f._scFences[0]->value=1;f._scCommandAllocator[0]->pending=false;
    { Recording recovered(f,0);assert(recovered.Get()==f._scCommandList[0]);recovered.CancelEmpty(); }
    std::puts("failed_signal_retried_on_original_queue=1 reuse_before_marker=0");
}

void errors()
{
    IFGFeature_Dx12 f;
    { Recording invalid(f,4); assert(!invalid.Get()); }
    f._scFences[0]->value=UINT64_MAX;
    f._scCommandAllocator[1]->fail=true;
    f._scCommandList[2]->resetFails=true;
    f._gameCommandQueue=nullptr;
    { Recording r(f,0); UINT slot=0; assert(r.Get(&slot) && slot==3);assert(!r.Submit()); }
    assert(f.game.executes==0 && !f._scCommandAllocator[0]->resets);
    f._gameCommandQueue=&f.game;
    {Recording none(f,0);assert(!none.Get());}

    IFGFeature_Dx12 g;
    for(int i=0;i<12;++i){ Recording r(g,0);assert(r.Get()==g._scCommandList[0]);r.CancelEmpty(); }
    assert(g.game.executes==0 && !g._scSlotUnavailable[0]);
    {Recording abandoned(g,0);assert(abandoned.Get());}
    assert(g._scSlotUnavailable[0] && g.game.executes==0);
    g._scCommandList[1]->closeFails=true;
    {Recording badClose(g,0);assert(badClose.Get()==g._scCommandList[1]);assert(!badClose.Submit());}
    assert(g.game.executes==0);
    auto* gpuInput=new IUnknown; // Observer survives deletion of the game/renderer owner.
    gpuInput->AddRef();
    g.game.signalResult=E_FAIL;
    {Recording untracked(g,0);assert(untracked.Get()==g._scCommandList[2]);untracked.Resources().Keep(gpuInput);assert(!untracked.Submit());}
    assert(g._scUnsignaledQueues[2]==&g.game && g.game.executes==1);
    Queue unrelated;
    unrelated.complete=true;
    g._gameCommandQueue=&unrelated;
    {Recording healthy(g,0);assert(healthy.Get()==g._scCommandList[3]);assert(healthy.Submit());}
    g._scCommandAllocator[3]->pending=false;
    auto* poison=g._scFences[2];poison->AddRef();poison->value=9999;
    gpuInput->Release();assert(gpuInput->refs==2);
    g.ReleasePresentCommandLists();
    DeferredRelease::Collect();assert(DeferredRelease::items.size()==1 && gpuInput->refs==2);
    poison->value=UINT64_MAX;DeferredRelease::Collect();assert(DeferredRelease::items.empty() && gpuInput->refs==1);poison->Release();gpuInput->Release();

    IFGFeature_Dx12 h;
    h._scAllocatorFenceValues[0]=UINT64_MAX-1;h._scFences[0]->value=UINT64_MAX-1;
    h._scFences[1]->Release();h._scFences[1]=nullptr;
    {Recording r(h,0);assert(r.Get()==h._scCommandList[2]);r.CancelEmpty();}
    assert(!h._scCommandAllocator[0]->resets && !h._scCommandAllocator[1]->resets);
    std::puts("negative_controls=invalid_input,removed_device,missing_fence,missing_queue,allocator_reset,list_reset,close,empty_cancel,abandon,signal,overflow");
}


void resize_discards_only_completed_owned_lists()
{
    IFGFeature_Dx12 f;
    auto* backbuffer=new IUnknown;
    {Recording r(f,0);assert(r.Get());r.Resources().Keep(backbuffer);assert(r.Submit());}
    assert(backbuffer->refs==2);
    assert(!f.PrepareForResize103() && backbuffer->refs==2);
    f._scFences[0]->value=1;f._scCommandAllocator[0]->pending=false;
    const auto before=f._scCommandAllocator[0]->resets;
    assert(f.PrepareForResize103());
    assert(f._scCommandAllocator[0]->resets==before && !f._scCommandList[0]->open);
    assert(backbuffer->refs==1);backbuffer->Release();
    {Recording r(f,0);assert(r.Get());
     std::thread resize([&]{assert(!f.PrepareForResize103());});resize.join();r.CancelEmpty();}
    f._uiCommandList[0]=new ID3D12GraphicsCommandList;f._uiCommandAllocator[0]=new Alloc;
    f._uiFence=new ID3D12Fence;f._uiAllocatorFenceValues[0]=3;
    f._uiCommandAllocator[0]->pending=true;
    assert(!f.PrepareForResize103());
    f._uiFence->value=3;f._uiCommandAllocator[0]->pending=false;
    assert(f.PrepareForResize103() && f._uiCommandAllocator[0]->resets==1);
    // An unsubmitted owned UI list may be closed and discarded, never executed.
    f._uiCommandList[0]->open=true;f._uiCommandListResetted[0]=true;
    f._uiEmptyRecording103[0]=false;
    assert(f.PrepareForResize103() && !f._uiCommandListResetted[0] && !f._uiCommandList[0]->open);
    f._uiAllocatorFenceValues[0]=UINT64_MAX;
    assert(!f.PrepareForResize103());f._uiAllocatorFenceValues[0]=0;
    f.game.AddRef();f._scUnsignaledQueues[0]=&f.game;
    const auto resets=f._scCommandAllocator[0]->resets;
    assert(!f.PrepareForResize103() && f._scCommandAllocator[0]->resets==resets);
    f._scUnsignaledQueues[0]=nullptr;f.game.Release();
    f._scCommandList[0]->resetFails=true;
    f._scEmptyRecording103[0]=false;
    assert(!f.PrepareForResize103() && f._scSlotUnavailable[0]);
    // Returned GPU work alone does not mean its native COM releases returned.
    IFGFeature_Dx12 g;
    auto& uses=FrameLifecycle::Dx12::Uses();uses.hold=true;
    {Recording r(g,0);assert(r.Get());assert(r.Submit());}
    uses.hold=false;g._scFences[0]->value=1;g._scCommandAllocator[0]->pending=false;
    auto held=g._scRetiredRecordings103[0].front();
    const auto nativeResets=g._scCommandList[0]->resets;
    assert(!g.PrepareForResize103());assert(!g.PrepareForResize103());
    assert(g._scCommandList[0]->resets==nativeResets);
    held->released=true;assert(g.PrepareForResize103());
    assert(g._scCommandList[0]->resets==nativeResets);
    std::puts("resize=completed-owned-reset-close busy=defer failed-signal=defer contention=defer user-lists=untouched");
}
int main(){postsubmit_ends_only_owned_replay();ring_and_teardown();four_busy_recover();recover_failed_signal();errors();resize_discards_only_completed_owned_lists();}

'''

with tempfile.TemporaryDirectory() as name:
    out = Path(name)
    for filename in ('GpuFence.h', 'GpuRetirement.h'):
        (out / filename).write_bytes((root / 'OptiScaler/misc' / filename).read_bytes())
    (out/'PresentDrawResources.h').write_bytes((root/'OptiScaler/misc/PresentDrawResources.h').read_bytes())
    for filename in ('d3d12.h', 'windows.h', 'DeferredRelease.h', 'unknwn.h'):
        (out / filename).write_text('#pragma once\n#include "fake.h"\n')
    (out / 'fake.h').write_bytes((root / 'tests/swapchain_queue_idle_140_fake.h').read_bytes())
    methods = [function(source, 'PresentDrawResources::~PresentDrawResources()'),
               function(source, 'void PresentDrawResources::Keep('),
               function(source, 'void PresentDrawResources::Release('),
               function(source, 'IFGFeature_Dx12::SCRecording::~SCRecording()'),
               function(source, 'bool IFGFeature_Dx12::RecoverSCSignal('),
               function(source, 'ID3D12GraphicsCommandList* IFGFeature_Dx12::SCRecording::Get('),
               function(source, 'void IFGFeature_Dx12::SCRecording::CancelEmpty('),
               function(source, 'bool IFGFeature_Dx12::SCRecording::Submit('),
               function(source, 'void IFGFeature_Dx12::ReleasePresentCommandLists('),
               function(source, 'bool IFGFeature_Dx12::WaitForUIAllocator('),
               function(source, 'bool IFGFeature_Dx12::SubmitUICommandList('),
               function(source, 'bool IFGFeature_Dx12::PrepareForResize103(')]
    for signature in ('bool IFGFeature_Dx12::OwnedRecordingRoom103(', 'bool IFGFeature_Dx12::EndOwnedRecording103('):
        if signature in (root/source).read_text():
            methods.append(function(source,signature))
    code = ('#define BUFFER_COUNT 4\n' + safe_release_macro() +
            fixture.replace('RECORDING', function(header, 'class SCRecording') + ';') +
            '\n'.join(methods) + driver)
    (out/'probe.cpp').write_text(code)
    subprocess.run([os.environ.get('CXX','g++'), '-std=c++20', '-O1', '-g', '-pthread',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-no-pie', '-I', name,
                    str(out/'probe.cpp'), '-o', str(out/'probe')], check=True)
    # The managed test host uses ptrace, which disables LeakSanitizer's scanner.
    # COM counts and event ownership are checked explicitly in the native fixture.
    subprocess.run([str(out/'probe')], check=True, env={
        **os.environ, 'ASAN_OPTIONS': os.environ.get('ASAN_OPTIONS', 'detect_leaks=0')})
