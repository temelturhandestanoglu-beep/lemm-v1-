#include "dlssnr/backend/NrEngineMenu.h"
#include "nr_asset_controller.inc"
#include <imgui/imgui_internal.h>
#include <iostream>
#include <chrono>
#include <thread>
#include <stdexcept>
#include <string>
#include <unordered_map>

static std::unordered_map<ImGuiID,ImRect> itemBounds;
static std::unordered_map<std::string,ImRect> labelBounds;
void ImGuiTestEngineHook_ItemAdd(ImGuiContext*,ImGuiID id,const ImRect& box,const ImGuiLastItemData*){itemBounds[id]=box;}
void ImGuiTestEngineHook_ItemInfo(ImGuiContext*,ImGuiID id,const char* label,ImGuiItemStatusFlags){
    if(label&&itemBounds.contains(id))labelBounds[label]=itemBounds[id];
}
void ImGuiTestEngineHook_Log(ImGuiContext*,const char*,...){}
const char* ImGuiTestEngine_FindItemDebugLabel(ImGuiContext*,ImGuiID){return nullptr;}

namespace B=DlssNr::Backend;
void Need(bool v,const char* why){if(!v)throw std::runtime_error(why);}
namespace V=DlssNr::AssetValidity;
namespace F=CheckFixture;
struct Panel {
    B::Kind running=B::Kind::Mochizuki,pending=running;
    B::NrAssetCheck controller;
    V::View files;
    bool& mochiReady=F::mochiReady;
    bool& danielReady=F::danielReady;
    bool selectable=true, parked=false, changeOnRead=false;
    unsigned& checks=F::hashes;
    unsigned queued=0;bool lastAvailable=false;
    ImVec2 validate{},combo{};
    void Frame(){
        if(!parked)F::Drain();
        controller.Tick(clockNow);
        itemBounds.clear();labelBounds.clear();
        ImGui::NewFrame();ImGui::SetNextWindowPos(ImVec2(30,30));ImGui::SetNextWindowSize(ImVec2(900,700));
        ImGui::Begin("NR engine regression");const auto start=ImGui::GetCursorScreenPos();
        validate=ImVec2(start.x+80,start.y+ImGui::GetTextLineHeightWithSpacing()+10);
#ifdef HF6_REAL_DANIEL
        const auto before=B::RequestedSelection();
        DrawReal(&controller);
        const auto after=B::RequestedSelection();
        if(before!=after){++queued;pending=after.kind;}
#else
        B::EngineMenu::Draw(running,pending,selectable,[&]{return controller.Picker();},[&]{controller.Click();},
            [&](B::Kind kind,bool available){++queued;lastAvailable=available;pending=kind;});
#endif
        files=controller.Picker();
        if(labelBounds.contains("Yerel model dosyalarını denetle"))validate=labelBounds.at("Yerel model dosyalarını denetle").GetCenter();
        if(GImGui->OpenPopupStack.Size==0){const auto r=GImGui->LastItemData.Rect;combo=r.GetCenter();}
#ifdef HF6_REAL_DANIEL
        if(GImGui->OpenPopupStack.Size==0)combo=realComboCenter;
#endif
        ImGui::End();ImGui::Render();
    }
    void Click(ImVec2 point){auto& io=ImGui::GetIO();io.AddMousePosEvent(point.x,point.y);Frame();
        io.AddMouseButtonEvent(0,true);Frame();io.AddMouseButtonEvent(0,false);Frame();Frame();}
    bool Open(){Click(combo);Frame();return GImGui->OpenPopupStack.Size!=0;}
    void Choose(int index){auto* window=ImGui::FindWindowByName("##Combo_00");
        Need(window&&window->Active,"engine choice popup not drawn");
        const char* label=index==0?"Mochizuki NR":index==1?"Daniel NR":"Kapalı";
        Need(labelBounds.contains(label),"real selectable item was not submitted");
        const ImVec2 point=labelBounds.at(label).GetCenter();
        Click(point);Frame();
    }
};
int main(int argc,char** argv){
 try{
    Need(argc>=2,"case required");const std::string name=argv[1];
    ImGui::CreateContext();auto& io=ImGui::GetIO();io.IniFilename=nullptr;
    GImGui->TestEngineHookItems=true;
    io.DisplaySize=ImVec2(1280,900);io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.Fonts->AddFontDefault();
#ifdef HF6_REAL_DANIEL
    Need(argc==3,"actual probe fixture path required");
    ConfigureRealProbe(argv[2],name=="actual_blocked_compat" || name=="unchanged-compat" || name=="warm-compat");
    namespace FE=Lemmylevni::Diagnostics::FaultEvidence;
    static std::atomic<std::uint64_t> queuedTicket{},startedTicket{},probedTicket{},probedRequest{};
    Need(FE::Adapter::Arm(),"recorder registration");
    FE::Adapter::Ready([](FE::Adapter::Call& c) noexcept {
        if(c.action!=FE::Adapter::Action::Observe || !c.correlation)return;
        if(c.site==FE::SiteId::NrAssetWorker && c.kind==FE::EventKind::Queued)queuedTicket=c.correlation->job;
        if(c.site==FE::SiteId::NrAssetWorker && c.kind==FE::EventKind::Started)startedTicket=c.correlation->job;
        if(c.site==FE::SiteId::DanielAssetProbe && c.domain==FE::ResultDomain::Boolean && c.raw==1){
            probedTicket=c.correlation->job;probedRequest=c.correlation->requestGeneration;
        }
    });
#endif
    Panel p;p.Frame();p.Frame();
#ifdef HF6_REAL_DANIEL
    if(name=="warm-compat"){
        const auto classic=std::filesystem::path(argv[2])/"mod/dlssnr-amd/dlssnr.bin";
        std::ofstream(classic)<<"optional model";
        p.Click(p.validate);
        std::this_thread::sleep_for(std::chrono::milliseconds(275));
        p.Frame();p.Frame();
        const auto reads=F::uiRootReads,modelReads=F::uiModelReads,compat=F::compatReads,hash=F::hashStarts;
        p.Frame();p.Frame();p.Frame();
        std::this_thread::sleep_for(std::chrono::milliseconds(280));
        p.Frame();p.Frame();
        const bool ok=F::compatReads>=compat+3 && F::observedModel==true && F::uiRootReads==reads &&
            F::uiModelReads==modelReads && !reads && !modelReads && F::hashStarts==hash;
        std::cout<<"compat_draws="<<F::compatReads-compat<<" ui_root="<<F::uiRootReads<<" ui_model="<<F::uiModelReads
                 <<" observed_model="<<F::observedModel.value_or(false)<<" hash_delta="<<F::hashStarts-hash<<"\n";
        std::filesystem::remove(classic);
        ++F::settingsGeneration;
        const auto beforeRefresh=F::compatReads;
        p.Frame();
        Need(F::compatReads==beforeRefresh,"stale settings displayed before refresh");
        p.Frame();
        Need(F::compatReads==beforeRefresh+1 && F::observedModel==false && !F::uiRootReads && !F::uiModelReads,
             "menu did not consume refreshed missing-model observation");
        Need(ok,"warm or expired compatibility draw queried storage or missed installed model");
    }else if(name=="daniel-denied" || name.starts_with("win-id-")){
        namespace fs=std::filesystem;
        const auto dir=fs::path(argv[2])/"mod/OptiScaler/DanielMFG/carrier";
        const auto file=dir/"amd_fidelityfx_dx12.dll";
        const auto perms=fs::status(dir).permissions();
        const bool good=name=="win-id-good";
        if(name=="daniel-denied")fs::permissions(dir,fs::perms::none);
        metadataFault=name=="win-id-open"?1u:name=="win-id-info"?2u:name=="win-id-zero"?3u:0u;
        auto input=*DanielRuntime::CaptureNrAssetInputs();
        auto detail=DanielRuntime::ProbeNrAssets(input);
        p.Click(p.validate);const auto full=p.files;
        const auto hashes=F::hashStarts,workers=F::launches;
        bool ok=full.State()==V::Phase::Checked && full.Mochi() && full.Daniel()==good &&
            detail.identity.complete==good && detail.valid==good;
        if(good){struct stat st{};Need(stat(file.c_str(),&st)==0,"carrier stat");
            ok &= detail.identity.files[3].volume==uint32_t(st.st_dev) && detail.identity.files[3].file==st.st_ino;}
        for(unsigned i=1;i<=3;++i){
            clockNow+=1001;p.Frame();p.Frame();
            ok &= p.files.word==full.word && F::launches==workers+i && F::hashStarts==hashes;
        }
        std::cout<<"complete="<<detail.identity.complete<<" valid="<<detail.valid<<" checked="<<(full.State()==V::Phase::Checked)
                 <<" mochi="<<full.Mochi()<<" daniel="<<full.Daniel()<<" polls="<<F::launches-workers
                 <<" extra_hashes="<<F::hashStarts-hashes;
        if(name=="daniel-denied")fs::permissions(dir,perms);
        metadataFault=0;
        if(!good){
            clockNow+=1001;p.Frame();p.Frame();
            ok &= p.files.State()==V::Phase::Unchecked && p.files.Ticket()!=full.Ticket();
            p.Click(p.validate);ok &= p.files.Mochi() && p.files.Daniel() && F::hashStarts>hashes;
            std::cout<<" recovered="<<(p.files.Mochi() && p.files.Daniel());
        }
        std::cout<<"\n";Need(ok,"provider-local identity, polling or recovery failure");
    }else if(name=="unbound-menu"){
        // The first Draw must not resolve an unpublished root. Park the worker at its real filesystem query.
        if(F::uiRootReads)throw std::runtime_error("unbound Draw performed root filesystem query");
        p.parked=true;F::parkRoot=true;p.Click(p.validate);
        auto w=std::async(std::launch::async,[]{F::Drain();});F::entered.acquire();
        // NativeRouteRequest caches its answer for 250 ms of steady-clock time.
        std::this_thread::sleep_for(std::chrono::milliseconds(275));
        const auto reads=F::uiRootReads,calls=F::uiRootCalls;
        p.Frame();p.Frame();
        const bool parked=w.wait_for(std::chrono::milliseconds(0))!=std::future_status::ready;
        const auto observations=F::uiRootCalls-calls, queries=F::uiRootReads-reads;
        F::resume.release();w.get();
        std::cout<<"parked="<<parked<<" ui_storage_roots="<<observations<<" ui_filesystem_queries="<<queries
                 <<" worker_filesystem_queries="<<F::rootReads<<"\n";
        Need(parked && observations && !queries && F::launches==1,"unpublished roots were not observed by Draw during first resolution");
    }else if(name.starts_with("stable-")){
        namespace fs=std::filesystem;
        const auto root=fs::path(argv[2])/"mod";
        const auto dir=root/"dlssnr-amd/aco", shader=dir/"d3d12_outer.nra";
        const auto permissions=fs::status(dir).permissions();
        const bool denied=name=="stable-denial",missing=name=="stable-missing",bad=name=="stable-bad-hash";
        auto flip=[&]{
            std::fstream file(shader,std::ios::binary|std::ios::in|std::ios::out);
            const char original=file.get();file.seekp(0);file.put(original^1);
            Need(file.good(),"fixture shader mutation failed");
        };
        if(bad)flip();
        if(denied)fs::permissions(dir,fs::perms::none);
        if(missing)fs::rename(dir,dir.string()+".parked");
        const auto selection=B::Assets::ResolveModelSelection(root,false,false);
        const auto initial=B::Assets::ObservePayloads(root,root,selection);
        p.Click(p.validate);
        const auto full=p.files;
        const bool accepted=full.State()==V::Phase::Checked && full.Daniel()
            && full.Mochi()==(name=="stable-valid") && RealAvailable();
        const auto hashes=F::hashStarts,workers=F::launches;
        bool polls=true;
        for(unsigned i=1;i<=3;++i){
            clockNow+=1001;p.Frame();p.Frame();
            polls &= p.files.word==full.word && RealAvailable() && F::hashStarts==hashes && F::launches==workers+i;
        }
        const auto final=B::Assets::ObservePayloads(root,root,selection);
        if(denied)fs::permissions(dir,permissions);
        if(missing)fs::rename(dir.string()+".parked",dir);
        if(bad)flip();
        std::cout<<"complete="<<initial.complete<<" stable="<<(initial==final)
                 <<" checked="<<(full.State()==V::Phase::Checked)<<" mochi="<<full.Mochi()<<" daniel="<<full.Daniel()
                 <<" global="<<RealAvailable()<<" accepted="<<accepted<<" poll_workers="<<F::launches-workers
                 <<" poll_hashes="<<F::hashStarts-hashes<<" polls="<<polls<<"\n";
        Need(initial.complete==!denied && initial==final && accepted && polls && workers==1,"independent stable Daniel publication");
    }else if(name!="actual_blocked_draw" && name!="actual_blocked_compat"){
        const auto root=std::filesystem::path(argv[2])/"mod";
        const auto kind=name.substr(0,name.find('-'));
        const auto target=kind=="runtime" || name=="bad-content" ? root/"dlssnr-amd/lemmylevni/MochizukiNative.dll" :
            kind=="weight"?root/"dlssnr-amd/CC_SMALL_FP8.bin":kind=="manifest"?root/"OptiScaler/h024-assets.json":
            root/"dlssnr-amd/aco/d3d12_outer.nra";
        const auto before=V::Read();
        bool correct=false;
        if(name=="bad-content"){
            std::fstream f(target,std::ios::binary|std::ios::in|std::ios::out);const char original=f.get();f.seekp(0);f.put(original^1);f.flush();
            p.Click(p.validate);correct=!p.files.Mochi() && p.files.Daniel();f.seekp(0);f.put(original);
        }else if(name.ends_with("-during")){
            p.parked=true;F::blockIo=true;p.Click(p.validate);auto pending=V::Read();
            auto w=std::async(std::launch::async,[]{F::Drain();});F::entered.acquire();
            std::filesystem::rename(target,target.string()+".parked");
            F::resume.release();w.get();
            std::filesystem::rename(target.string()+".parked",target);
            correct=V::Read().Ticket()!=pending.Ticket() && !V::Read().Mochi() && !RealAvailable();
        }else{
            p.Click(p.validate);const auto checked=p.files;
            Need(checked.Mochi() && checked.Daniel(),"full real hash did not establish both engines");
            const auto hashes=F::hashStarts;
            const auto backup=target.string()+".parked";
            const bool changed=!name.starts_with("unchanged-");
            const bool replaced=changed && (kind=="runtime" || kind=="shader");
            if(changed)std::filesystem::rename(target,backup);
            if(replaced){
                std::filesystem::copy_file(backup,target);
                std::fstream clone(target,std::ios::binary|std::ios::in|std::ios::out);
                const char original=clone.get();clone.seekp(0);clone.put(original^1);clone.close();
                std::filesystem::last_write_time(target,std::filesystem::last_write_time(backup));
                std::cout<<"same_size="<<(std::filesystem::file_size(target)==std::filesystem::file_size(backup))
                         <<" same_mtime="<<(std::filesystem::last_write_time(target)==std::filesystem::last_write_time(backup))<<" ";
            }
            clockNow+=1001;p.Frame();p.Frame();
            if(replaced)std::filesystem::remove(target);
            if(changed)std::filesystem::rename(backup,target);
            correct=F::hashStarts==hashes && (name.starts_with("unchanged-") ? p.files.word==checked.word && RealAvailable() :
                    V::Read().Ticket()!=checked.Ticket() && !V::Read().Mochi() && !RealAvailable());
        }
        std::cout<<"case="<<name<<" before="<<before.word<<" final="<<V::Read().word<<" sha_opens="<<F::hashStarts
                 <<" host_hashes="<<p.checks<<" correct="<<correct<<"\n";
        Need(correct,"actual digest/identity/metadata publication");
    }else
#endif

    if(name=="name"){
        Need(std::string(B::EngineMenu::Name(B::ParseKind("daniel")))=="Daniel NR","Daniel is presented as Off");
    }else if(name=="explicit_validation"){
        Need(p.checks==0&&!(p.files.State()==V::Phase::Checked),"draw performed implicit asset work");
        p.Click(p.validate);Need(p.checks==1&&(p.files.State()==V::Phase::Checked),"explicit validation action did not run");
        for(int i=0;i<12;++i)p.Frame();Need(p.checks==1&&p.queued==0,"ordinary draw repeated asset work or queued selection");
        p.mochiReady=p.danielReady=true;p.Click(p.validate);Need(p.checks==2&&p.files.Mochi(),"recheck did not refresh availability");
    }else if(name=="blocked_draw" || name=="actual_blocked_draw" || name=="actual_blocked_compat"){
        p.parked=true;F::blockIo=true;p.Click(p.validate);
        Need(F::launches==1 && !p.checks && p.files.State()==V::Phase::Pending,"Draw failed to return before I/O");
        std::thread worker([]{F::Drain();});F::entered.acquire();
#ifdef HF6_REAL_DANIEL
        // Expire the production route cache while the worker holds its file in an actual SHA read.
        std::this_thread::sleep_for(std::chrono::milliseconds(260));
#endif
        p.Click(p.validate);p.Click(p.validate);for(int i=0;i<15;++i)p.Frame();
        Need(p.Open(),"pending check prevented Off selection");p.Choose(2);
        const bool interactive=p.queued==1 && p.pending==B::Kind::Off && F::launches==1;
#ifdef HF6_REAL_DANIEL
        const auto afterOff=B::RequestedSelection();
        const bool offInvalidated=afterOff.kind==B::Kind::Off && afterOff.generation>F::generation && V::Read().State()==V::Phase::Unchecked;
#else
        V::Invalidate();
#endif
        F::resume.release();worker.join();
#ifdef HF6_REAL_DANIEL
        std::cout<<"off_generation="<<afterOff.generation<<" invalidated="<<offInvalidated<<" file_hashes="<<F::hashStarts<<" host_hashes="<<F::hashes<<" compatibility_reads="<<F::compatReads<<" native_queries="<<F::nativeReads<<" workers="<<F::launches<<"\n";
        Need((name!="actual_blocked_compat" || F::compatReads>0) && F::nativeReads>0 && offInvalidated && !RealAvailable() && queuedTicket!=0 && queuedTicket==startedTicket && startedTicket==probedTicket &&
             probedRequest==F::generation,"actual hash result/worker correlation or stale global publication");
#endif
        Need(interactive && !p.controller.Picker().Daniel(),"Off, single-flight, or stale result failed");
    }else if(name=="unchanged_polls"){
        p.danielReady=p.mochiReady=true;p.Click(p.validate);auto first=p.files;
        Need(first.Mochi() && first.Daniel(),"full check did not publish");
        for(int i=1;i<=3;++i){
            clockNow+=1001;p.parked=true;p.Frame();
            Need(F::queued && p.files.word==first.word && V::Read().Daniel(),"poll closed chooser or Daniel");
            p.parked=false;p.Frame();
            Need(p.files.word==first.word && p.checks==1 && F::launches==unsigned(i+1) && p.pending==p.running,"unchanged poll changed ticket/hash/engine");
        }
    }else if(name=="stale_poll"){
        p.danielReady=true;p.Click(p.validate);auto old=p.files;
        clockNow+=1001;p.parked=true;p.Frame();p.Click(p.validate);
        Need(F::launches==2 && p.files.State()==V::Phase::Pending && p.files.Ticket()!=old.Ticket(),"explicit request during poll lost");
        auto newTicket=p.files.Ticket();F::Drain(); // panel closed; queued full check must still complete.
        Need(V::Read().Ticket()==newTicket && V::Read().Daniel() && F::launches==2,"closed panel stranded or duplicated the queued check");
        p.parked=false;p.Frame();p.Frame();
        Need(p.files.Ticket()==newTicket && p.files.Daniel() && p.checks==2,"stale poll overwrote newer result");
    }else if(name=="start_failures"){
        F::failModule=true;p.Click(p.validate);Need(p.files.State()==V::Phase::StartFailed&&!F::drops,"module ref failure");
        F::failModule=false;F::failThread=true;p.Click(p.validate);Need(p.files.State()==V::Phase::StartFailed&&F::drops==1,"thread error leaked module");
        F::failThread=false;p.danielReady=true;p.Click(p.validate);Need(p.files.Daniel() && F::drops==2,"failed start retained busy");
    }else if(name=="exception"){
        F::throwCapture=true;p.Click(p.validate);Need(p.files.State()==V::Phase::StartFailed && !F::launches,"capture exception escaped or stranded Pending");
        F::throwCapture=false;F::throwIo=true;p.Click(p.validate);Need(!p.files.Daniel() && F::drops==1,"probe exception published ready or leaked");
        F::throwIo=false;p.danielReady=true;p.Click(p.validate);Need(p.files.Daniel() && F::drops==2,"exception retained busy");
    }else if(name=="capture_contention"){
        p.danielReady=true;p.Click(p.validate);F::noCapture=true;p.Click(p.validate);
        Need(!p.files.Daniel() && !V::Read().Daniel() && p.files.State()==V::Phase::Pending,"old availability survived contended capture");
        F::noCapture=false;p.Frame();p.Frame();Need(p.files.Daniel() && p.checks==2,"deferred capture lost explicit check");
    }else if(name=="same_draw_recheck"){
        p.danielReady=true;p.Click(p.validate);p.parked=true;p.Click(p.validate);
        Need(!p.files.Daniel() && p.Open(),"recheck kept old availability");
        p.Choose(1);Need(!p.queued,"unverified pending engine was queued");F::Drain();
    }else if(name=="not_checked"){
        Need(p.Open()&&p.queued==0,"Off choice unavailable before optional asset validation");
        p.Choose(1);Need(p.queued==0,"unverified Daniel selection was admitted");
    }else if(name=="choose_off"){
        Need(p.Open(),"Off choice unavailable");p.Choose(2);
        Need(p.queued==1&&p.lastAvailable&&p.pending==B::Kind::Off,"Off request requires models");
        Need(p.running==B::Kind::Mochizuki,"request falsely changed the observed active owner");
    }else if(name=="future_schema"){
        p.selectable=false;p.mochiReady=p.danielReady=true;p.Click(p.validate);
        Need(!p.Open()&&p.queued==0,"unsupported profile schema accepted selection");
    }else if(name=="choose_daniel"||name=="independent_availability"){
        p.danielReady=true;p.mochiReady=name=="choose_daniel";p.Click(p.validate);
        Need(p.Open(),"two-engine chooser unavailable");p.Choose(1);
        Need(p.queued==1&&p.lastAvailable&&p.pending==B::ParseKind("daniel"),"Daniel request was not queued from its own availability");
        Need(p.running==B::Kind::Mochizuki&&p.checks==1,"selection changed live owner or reran validation");
    }else if(name=="unavailable_daniel"){
        p.mochiReady=true;p.Click(p.validate);Need(p.Open(),"chooser missing for verified Mochizuki");p.Choose(1);
        Need(p.queued==0&&p.pending==B::Kind::Mochizuki,"unavailable Daniel changed the request");
    }else if(name=="return_mochi"){
        p.running=p.pending=B::ParseKind("daniel");p.mochiReady=p.danielReady=true;p.Click(p.validate);
        Need(p.Open(),"chooser missing in Daniel session");p.Choose(0);
        Need(p.queued==1&&p.lastAvailable&&p.pending==B::Kind::Mochizuki,"return to Mochizuki was not queued");
        Need(p.running==B::ParseKind("daniel"),"queued request mutated live Daniel owner");
    }else throw std::runtime_error("unknown case");
    ImGui::DestroyContext();std::cout<<"PASS "<<name<<" actual_imgui=true windows=false\n";return 0;
 }catch(const std::exception& e){if(ImGui::GetCurrentContext())ImGui::DestroyContext();std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
