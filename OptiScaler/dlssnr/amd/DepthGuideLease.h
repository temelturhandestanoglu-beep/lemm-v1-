#pragma once
#include "DepthSubmission.h"

namespace Dx12SceneDepth
{
// A writable output is excluded by any handoff reference, including before the renderer takes its mutex.
struct Output
{
    Plane plane;
    Proof conversion;
    ComPtr<ID3D12Device> device;
};
class GuideLease
{
    struct Reader {
        std::atomic_bool reserved{false};
        std::shared_ptr<Output> output;
        Proof cover;
        ComPtr<ID3D12Fence> frame;
        UINT64 frameValue=0;
        bool outstanding=false;
    };
    static auto& Readers() {
        union Storage { std::array<Reader,8> value; Storage():value{}{} ~Storage(){} };
        static Storage storage;
        return storage.value;
    }
    static auto& Pending() { static std::atomic<unsigned> n{}; return n; }
    Reader* reader=nullptr;
    bool used=false, possible=false;
    explicit GuideLease(Reader* r) : reader(r) {}
    void Release() {
        if(!reader) return;
        if(possible) { reader->outstanding=true; ++Pending(); }
        else reader->output.reset();
        reader->reserved.store(false,std::memory_order_release);
        reader=nullptr;
    }
  public:
    GuideLease()=default;
    GuideLease(GuideLease&& other) noexcept : reader(std::exchange(other.reader,nullptr)),
        used(other.used),possible(other.possible) {}
    GuideLease(const GuideLease&)=delete;
    ~GuideLease() { Release(); }
    static void Service() {
        if(!Pending().load()) return;
        for(auto& r:Readers()) {
            if(r.reserved.exchange(true)) continue;
            if(r.outstanding) {
                bool complete=false,removed=FAILED(r.output->device->GetDeviceRemovedReason());
                if(r.frame) {
                    const auto done=r.frame->GetCompletedValue();
                    removed=removed || done==UINT64_MAX;
                    complete=!removed && done>=r.frameValue;
                } else if(!removed) {
                    const auto state=r.cover.Poll();
                    removed=state==Proof::State::Removed;
                    complete=state==Proof::State::Complete;
                }
                if(complete || removed) {
                    r.frame.Reset(); r.cover.pending=false; r.output.reset();
                    if(removed) r.cover={};
                    r.outstanding=false; --Pending();
                }
            }
            r.reserved=false;
        }
    }
    static GuideLease HandOff(const std::shared_ptr<Output>& out) {
        if(!out || FAILED(out->device->GetDeviceRemovedReason())) return {};
        for(auto& r:Readers()) {
            if(r.reserved.exchange(true)) continue;
            if(!r.outstanding) {
                if(!r.cover.fence || r.cover.owner!=out->conversion.owner) {
                    r.cover={};
                    if(!r.cover.Init(out->conversion.queue.Get(),out->device.Get())) {
                        r.reserved=false; return {};
                    }
                }
                if(r.cover.value<UINT64_MAX-1) { r.output=out; return GuideLease(&r); }
            }
            r.reserved=false;
        }
        return {};
    }
    ID3D12Resource* Source(ID3D12CommandQueue* q) const {
        return reader && SUCCEEDED(reader->output->device->GetDeviceRemovedReason()) && Identity(q)==reader->output->conversion.owner ? reader->output->plane.resource.Get() : nullptr;
    }
    void Recorded(ID3D12Resource* r) { used=reader && r && reader->output->plane.resource.Get()==r; }
    void BeforeSubmit() { if(used && !possible) possible=reader->cover.Arm(); }
    // The Context proved that Execute did not forward this frame. No completion
    // is manufactured and an already published covering frame is never erased.
    void DiscardUnsubmitted() {
        if(!reader || reader->frame)return;
        if(possible){reader->cover.pending=false;reader->cover.confirmed=false;}
        possible=false;used=false;
    }
    void FrameSignal(ID3D12Fence* f,UINT64 value,HRESULT hr) {
        if(possible && SUCCEEDED(hr)) { reader->frame=f; reader->frameValue=value; }
    }
};
}
