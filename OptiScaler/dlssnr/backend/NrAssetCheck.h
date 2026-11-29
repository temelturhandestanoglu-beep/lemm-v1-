#pragma once
#include "NrEngineAssets.h"
#include "NrCheckedAsset.h"
#include "LemmylevniControls.h"
#include "MochizukiRouteController.h"
#include "Selector.h"
#include "../../framegen/nvngx/DanielRuntime.h"
#include "../../diagnostics/FaultEvidenceOperations.h"
#include <memory>

namespace DlssNr::Backend {
// UI owns intent and nextPoll. Only the work owner touches observed. The atomic
// slot hands ownership (including the cache) from one worker to the next.
class NrAssetCheck {
    using View=AssetValidity::View;
    using Phase=AssetValidity::Phase;
    using Origin=AssetValidity::Origin;
public:
    struct Inputs {
        Live::Request selection;
        std::uint64_t settings;
        DanielRuntime::NrAssetInputs daniel;
    };
    static std::optional<Inputs> Capture() {
        auto selection=RequestedSelection();
        auto settings=MochizukiSettingsGeneration();
        auto daniel=DanielRuntime::CaptureNrAssetInputs();
        if(!daniel || selection!=RequestedSelection() || settings!=MochizukiSettingsGeneration())return {};
        return Inputs{selection,settings,std::move(*daniel)};
    }
    static View TryRead(const Inputs& input) {
        const auto view=AssetValidity::Read();
        return Current(input) && view.Ticket()==input.daniel.publication.Ticket() ? view : View{};
    }
    static View Picker() {
        const auto view=AssetValidity::Read();
        return view.Source()==Origin::Picker ? view : View{};
    }
    static void Invalidate() {AssetValidity::Invalidate();}
    void Request(Inputs input) {
        const auto old=input.daniel.publication;
        if(old.Source()==Origin::Picker && old.State()==Phase::Pending)return;
        if(!Current(input))return;
        input.daniel.publication=AssetValidity::Advance(old,Phase::Pending,Origin::Picker);
        if(input.daniel.publication.State()!=Phase::Pending)return;
        nextPoll=GetTickCount64()+1000;
        Launch(std::move(input),false);
    }
    void Click() {
        // Contention or an in-flight bootstrap may defer capture to a later Draw.
        const auto old=AssetValidity::Read();
        if(old.Source()==Origin::Picker && old.State()==Phase::Pending)return;
        if(old.Source()==Origin::Bootstrap && old.State()==Phase::Pending)intent=old.Ticket();
        else{
            const auto pending=AssetValidity::Advance(old,Phase::Pending,Origin::Picker);
            if(pending.State()!=Phase::Pending)return;
            intent=pending.Ticket();
        }
        Tick(GetTickCount64());
    }
    void Tick(std::uint64_t now) noexcept {
        try { Drive(now); }
        catch(...) {
            const auto view=AssetValidity::Read();
            if(intent && view.Ticket()==*intent && view.Source()==Origin::Picker)
                StartFailed(view,false);
            intent.reset();
            nextPoll=now+1000;
        }
    }
private:
    void Drive(std::uint64_t now) {
        if(intent){
            if(*intent!=AssetValidity::Read().Ticket())intent.reset();
            else if(auto input=Capture()){
                const auto ticket=*intent;intent.reset();
                if(input->daniel.publication.Ticket()==ticket){
                    if(input->daniel.publication.Source()==Origin::Picker &&
                       input->daniel.publication.State()==Phase::Pending){
                        nextPoll=now+1000;
                        Launch(std::move(*input),false);
                    }
                    else Request(std::move(*input));
                }
            }
        }
        if(now<nextPoll || slot.load(std::memory_order_acquire) || Picker().State()!=Phase::Checked)return;
        if(auto input=Capture();input && input->daniel.publication.Source()==Origin::Picker &&
                            input->daniel.publication.State()==Phase::Checked) {
            nextPoll=now+1000;
            Launch(std::move(*input),true);
        }
    }
    struct MochiIdentity {
        mochi::storage::Roots roots;
        bool usable{};
        Assets::ModelSelection model;
        Assets::PayloadIdentity payload;
        bool operator==(const MochiIdentity& other) const {
            return roots.module==other.roots.module && roots.data==other.roots.data &&
                roots.valid==other.roots.valid && usable==other.usable && model==other.model &&
                payload==other.payload;
        }
    };
    struct Observation {
        std::uint64_t ticket{};
        MochiIdentity mochi;
        DanielRuntime::NrAssetIdentity daniel;
    };
    std::optional<Observation> observed;
    std::optional<std::uint64_t> intent;
    std::uint64_t nextPoll=0;

    struct Task {
        NrAssetCheck* owner;
        HMODULE module;
        Inputs input;
        LmvEvidence::Correlation evidence;
        bool poll;
    };
    // null = idle, active = a worker owns the gate, other = its one queued
    // replacement. A poll never queues behind a worker. Closing the panel
    // after an explicit click cannot strand the replacement.
    Task active{};
    std::atomic<Task*> slot{};
    static bool Current(const Inputs& input) {
        return input.selection==RequestedSelection() && input.settings==MochizukiSettingsGeneration();
    }
    static MochiIdentity ObserveMochi(const Inputs& input) {
        MochiIdentity result;
        result.roots=LemmylevniControls::StorageRoots();
        result.usable=mochi::storage::Usable(result.roots);
        if(result.usable)result.model=Assets::ResolveModelSelection(result.roots.data,
            input.daniel.original,input.daniel.pendingInt4);
        if(result.usable)result.payload=Assets::ObservePayloads(result.roots.module,result.roots.data,result.model);
        return result;
    }
    static bool VerifyMochi(const MochiIdentity& files) {
        return files.usable && Assets::VerifyMochi(files.roots.module,files.roots.data,files.model,
            [](const auto& path,auto bytes,const auto& sha){
                CheckedAsset asset;
                return asset.Open(path,bytes,sha);
            });
    }
    bool Run(const Task& task) {
        const auto& input=task.input;
        const auto view=input.daniel.publication;
        if(TryRead(input).word!=view.word)return false;
        auto mochi=ObserveMochi(input);
        if(task.poll){
            const auto daniel=DanielRuntime::ObserveNrAssets(input.daniel);
            const bool unchanged=mochi.payload.complete && observed && observed->ticket==view.Ticket() && observed->mochi==mochi &&
                daniel.complete && observed->daniel==daniel;
            if(!unchanged)AssetValidity::Invalidate(view);
            return unchanged;
        }
        const auto before=DanielRuntime::ObserveNrAssets(input.daniel);
        const bool mochiValid=VerifyMochi(mochi);
        auto result=DanielRuntime::ProbeNrAssets(input.daniel);
        if(!mochi.payload.complete || before!=result.identity || !(mochi==ObserveMochi(input)) || !Current(input)){
            AssetValidity::Invalidate(view);
            return false;
        }
        if(!DanielRuntime::AcceptNrAssetResult(input.daniel,result,mochiValid))return false;
        observed.emplace(Observation{view.Ticket(),std::move(mochi),std::move(result.identity)});
        return true;
    }
    static void Execute(Task* raw) {
        std::unique_ptr<Task> task(raw);
        LmvEvidence::Context context(task->evidence);
        LmvEvidence::Scope work(LmvEvidence::Site::NrAssetWorker,LmvEvidence::EvidenceClass::FileIo,task->evidence);
        LmvEvidence::Milestone(LmvEvidence::Site::NrAssetWorker,LmvEvidence::EventKind::Started);
        auto outcome=LmvEvidence::Outcome::Cancelled;
        try {if(task->owner->Run(*task))outcome=LmvEvidence::Outcome::Returned;}
        catch(...){
            if(task->poll)AssetValidity::Invalidate(task->input.daniel.publication);
            else AssetValidity::Finish(task->input.daniel.publication,Phase::Checked,false,false,AssetValidity::Reason::Error);
            outcome=LmvEvidence::Outcome::Failed;
        }
        task.reset();
        work.Finish(outcome);
    }
    static DWORD WINAPI Worker(void* opaque) {
        auto* task=static_cast<Task*>(opaque);
        auto& owner=*task->owner;
        const auto module=task->module;
        for(;;){
            Execute(task);
            auto* active=&owner.active;
            if(owner.slot.compare_exchange_strong(active,nullptr,std::memory_order_acq_rel))break;
            task=owner.slot.exchange(&owner.active,std::memory_order_acq_rel);
        }
        FreeLibraryAndExitThread(module,0);
    }
    static void StartFailed(View view,bool poll) {
        if(!poll)AssetValidity::Finish(view,Phase::StartFailed,false,false,AssetValidity::Reason::Error);
    }
    void Launch(Inputs input,bool poll) {
        const auto view=input.daniel.publication;
        auto key=LmvEvidence::Request({},input.selection.generation);
        key.valid|=LmvEvidence::Correlation::Job;
        key.job=view.Ticket();
        std::unique_ptr<Task> task(new(std::nothrow) Task{this,nullptr,std::move(input),key,poll});
        if(!task){StartFailed(view,poll);return;}
        auto* previous=slot.load(std::memory_order_acquire);
        for(;;){
            if(poll && previous)return;
            // Transfer the raw Task only through the successful CAS. The UI
            // never dereferences a transferred task.
            auto* next=previous?task.get():&active;
            if(slot.compare_exchange_weak(previous,next,std::memory_order_acq_rel))break;
        }
        if(previous){
            task.release();
            if(previous!=&active)delete previous;
            LmvEvidence::Observe(LmvEvidence::Site::NrAssetWorker,LmvEvidence::EventKind::Queued,key,LmvEvidence::Value(poll));
            return;
        }
        HMODULE module=nullptr;
        if(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,reinterpret_cast<LPCWSTR>(&Worker),&module)){
            task->module=module;
            auto* owned=task.release();
            if(auto thread=CreateThread(nullptr,0,Worker,owned,0,nullptr)){
                LmvEvidence::Observe(LmvEvidence::Site::NrAssetWorker,LmvEvidence::EventKind::Queued,key,LmvEvidence::Value(poll));
                CloseHandle(thread);return;
            }
            delete owned;
            FreeLibrary(module);
        }
        slot.store(nullptr,std::memory_order_release);
        StartFailed(view,poll);
    }
};
}
