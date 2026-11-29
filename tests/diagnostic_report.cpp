#include <iostream>
#if !__has_include("diagnostics/DiagnosticReport.h")
int main() { std::cerr << "FAIL: production diagnostic ZIP feature is missing\n"; return 1; }
#else
#include "diagnostics/DiagnosticReport.h"
#include "diagnostics/DiagnosticReportFiles.h"
#include <fstream>
#include <thread>
#include <barrier>
#include <limits>
using namespace Lemmylevni;
using namespace Diagnostics;
namespace fs = std::filesystem;
static unsigned assertions=0, scenarios=0;
static void check(bool value, const char* message) { ++assertions; if(!value) throw std::runtime_error(message); }
template<class F> static void rejects(F&& f, const char* message) {
    bool rejected=false;try{f();}catch(const ReportError&){rejected=true;}check(rejected,message);
}
static void put(const fs::path& p, const std::string& s) {std::ofstream out(p,std::ios::binary);out<<s;check(bool(out),"fixture write");}
static std::string get(const fs::path& p) {std::ifstream in(p,std::ios::binary);return {std::istreambuf_iterator<char>(in),{}};}
int main(int argc,char**argv) {
    try {
        check(argc==2,"output directory required");fs::path out=argv[1];fs::create_directories(out);
        Redactor redact;
        redact.AddLiteral("Mustafa", "[KULLANICI]");
        redact.AddLiteral("MUSTAFA-PC", "[BİLGİSAYAR]");
        redact.AddLiteral("Çağrı Şen", "[KULLANICI]");
        const std::string privateText="User=Mustafa Computer=MUSTAFA-PC\nOwner=Çağrı Şen\n"
            "ModelPath=C:\\Users\\Mustafa\\Oyunlar [Türkçe]\\model.bin\n"
            "Lut=\"D:/Belgeler [Eski]/özel renk.cube\"\n"
            "TEMP=\\\\MUSTAFA-PC\\Users\\özel dizin\\tmp\n"
            "File=/home/mustafa/kişisel klasör/anahtar.txt\n"
            "MochizukiFastEnabled=true\n";
        const auto masked=redact.Apply(privateText);
        check(masked.find("Mustafa")==std::string::npos,"user name removed");
        check(masked.find("MUSTAFA-PC")==std::string::npos,"computer removed before user substring");
        check(masked.find("Çağrı Şen")==std::string::npos,"Turkish name removed");
        check(masked.find("özel renk")==std::string::npos && masked.find("kişisel klasör")==std::string::npos,"personal paths fully masked");
        check(masked.find("MochizukiFastEnabled=true")!=std::string::npos,"technical INI key preserved");++scenarios;

        check(redact.Apply("account=mustafa; account=MUSTAFA").find("mustafa")==std::string::npos,"ASCII case variants masked");
        check(redact.Apply("{\"path\":\"C:\\\\Users\\\\Mustafa\\\\foo.txt\"}").find("foo.txt")==std::string::npos,"escaped JSON path masked");++scenarios;
        rejects([&]{redact.Apply(std::string(MaxAttachmentBytes+1,'x'));},"bounded redactor");++scenarios;

        ReportData data;data.createdUtc="2026-11-06T12:00:00Z";data.productVersion="1.1-test";
        Telemetry::FrameDrop::Recorder dropRecorder;
        Telemetry::FrameDrop::Frame drop;drop.owner=1;drop.providerContext=2;drop.source=3;
        drop.atMs=1000;drop.sequence=1;drop.provider=Telemetry::FrameDrop::Provider::ANR;
        drop.failure=Telemetry::FrameDrop::Failure::Copy;drop.presentResult=-1;
        dropRecorder.Observe(drop);
        data.frameDrop=FrameDropJson(dropRecorder.Read(1000));
        check(data.frameDrop["son_kareler"].size()==1,"drop recorder frames enter report");
        check(data.frameDrop["son_kareler"][0]["sdk_fps"].is_null(),"unknown SDK rate is not zero");
        check(data.frameDrop["son_kareler"][0]["cpu_ms"]["allocator_bekleme"].is_null(),"unmeasured CPU wait is unknown");
        check(data.frameDrop["olay"]["tetik"]=="Köprü/sunum hatası","actual failure event serialized");
        check(BuildSummary(data)["fps_dusus_kaydi"]["son_kareler"].size()==1,"summary owns saved trace");
        check(BuildSummary(data)["mfg"].contains("istenen_motor"),"report distinguishes requested and active FG provider");
        ++scenarios;
        data.gpuName="AMD Radeon RX 9070 XT";data.apiName="DirectX 12";data.architecture="x64";
        data.nrRequested=true;data.mfgRequested=true;data.requestedMultiplier=6;
        data.telemetryNow=1000;data.runtimeNow=1000;data.hasRuntime=true;
        data.runtime.struct_size=sizeof(MochizukiNrInfo);data.runtime.active_model=MOCHIZUKI_NR_MODEL_SMALL;
        data.runtime.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED|MOCHIZUKI_NR_MODEL_BASE_PINNED;
        data.runtime.model_generation=3;data.runtime.model_bytes=12345;data.runtime.frames=100;
        const std::string modelSha(64,'a');std::memcpy(data.runtime.model_sha256,modelSha.c_str(),65);
        data.runtime.fast_state=MOCHIZUKI_NR_FAST_SUBMITTED;data.runtime.fast_observed_tick=900;
        data.runtime.fast_requested_passes=3;data.runtime.fast_real_passes=2;
        data.runtime.memory_flags=1;data.runtime.memory_observed_tick=800;
        data.runtime.memory_usage_bytes=1024;data.runtime.memory_budget_bytes=4096;data.runtime.memory_required_bytes=2048;
        auto& native=data.routes[0];native.enabled=true;native.context=1;native.requested=6;native.accepted=4;native.capacity=6;
        native.gameFps={true,60};native.sdkQueuedFps={true,180};native.lastSdkQueued={true,3};
        native.motion=Telemetry::Motion::Estimated;
        auto& child=data.routes[1];child.enabled=true;child.context=2;child.gameFps={true,55};
        auto& neural=data.routes[(std::size_t)Telemetry::Route::Neural];neural.enabled=true;neural.context=3;
        neural.neuralMs={true,4.5};neural.neuralSampleAt=900;neural.model=Telemetry::ModelIdentity::FromInfo(data.runtime);
        data.components.push_back({"MochizukiNrRuntime.dll","0.0-test",std::string(64,'b'),1024,"Dosyanın tamamı okundu"});
        data.requestedFgEngine="Daniel DLSS MFG";data.activeFgEngine="XeMFG";data.danielStatus="Dosyalar bulunamadı";
        auto report=BuildSummary(data);
        check(report["mfg"]["istenen_motor"]=="Daniel DLSS MFG","requested Daniel is never relabeled as ANR");
        check(report["mfg"]["etkin_motor"]=="XeMFG","next-launch Daniel does not forge active provider");
        check(report["mfg"]["daniel_durumu"]=="Dosyalar bulunamadı","Daniel failure status retained");
        check(report["nr"]["model"]["sha256"]==modelSha,"full model hash preserved");
        check(report["bilesenler"][0]["sha256"]==std::string(64,'b'),"full component hash preserved");
        check(report["olcum_yollari"][0]["oyun_fps"]==60,"native game present FPS kept");
        check(report["olcum_yollari"][1]["oyun_fps"].is_null(),"child rate never game FPS");
        check(report["olcum_yollari"][1]["sdk_girdi_fps"]==55,"child input rate separately retained");
        check(report["olcum_yollari"][0]["uretilen_kare"].is_null(),"queued count never generation proof");
        check(report["olcum_yollari"][0]["kesin_grup_carpani"].is_null(),"accepted count never applied multiplier");
        check(report["nr"]["guncel_gpu_ms"]==4.5,"fresh completed GPU sample retained");
        check(report["nr"]["fast"]["guncel"]==true,"recent Fast plan");++scenarios;

        data.runtimeNow=5000;data.telemetryNow=5000;report=BuildSummary(data);
        check(report["nr"]["guncel_gpu_ms"].is_null(),"stale neural sample omitted");
        check(report["nr"]["fast"]["guncel"]==false,"stale plan marked historic");
        check(report["nr"]["vram"]["son_kontrol_yasi_ms"]==4200,"VRAM admission age not live claim");++scenarios;
        data.telemetryNow=1000;data.runtimeNow=1000;data.runtime.model_generation=4;report=BuildSummary(data);
        check(report["nr"]["guncel_gpu_ms"].is_null(),"old model sample rejected");++scenarios;
        data.runtime.model_generation=3;data.runtime.memory_flags=2;report=BuildSummary(data);
        check(report["nr"]["vram"]["yapay"]==true && report["nr"]["vram"]["butce_bayt"].is_null(),"synthetic budget never hardware budget");++scenarios;
        data.runtime.struct_size=352;report=BuildSummary(data);
        check(report["nr"]["model"]["sha256"].is_null(),"old ABI tail not read");++scenarios;
        data.runtime.struct_size=sizeof(MochizukiNrInfo);data.runtime.memory_flags=1;
        data.runtime.model_sha256[12]='x';report=BuildSummary(data);
        check(report["nr"]["model"]["sha256"].is_null(),"malformed hash rejected");data.runtime.model_sha256[12]='a';++scenarios;
        native.gameFps={true,std::numeric_limits<double>::quiet_NaN()};report=BuildSummary(data);
        check(report["olcum_yollari"][0]["oyun_fps"].is_null(),"nonfinite metric rejected");native.gameFps={true,60};++scenarios;

        auto& observer=data.observers[0];observer.available=true;observer.snapshot.state=Telemetry::Presentation::ObserverState::Running;
        observer.snapshot.displayedFps={180,10,1,0};observer.snapshot.flags=Telemetry::Presentation::WindowEventLoss;
        report=BuildSummary(data);check(report["olcum_yollari"][0]["sunum_gözlemi"]["görüntülenen_fps"].is_null(),"ETW loss invalidates derived values");
        observer.snapshot.flags=0;report=BuildSummary(data);
        check(report["olcum_yollari"][0]["sunum_gözlemi"]["görüntülenen_fps"]==180,"valid OS evidence retained");++scenarios;
        native.displayTarget={123,456,7};observer.snapshot.source.processId=123;observer.snapshot.source.hwnd=456;observer.snapshot.source.epoch=7;
        check(MatchesCachedPresentation(observer.snapshot,native,900,1000),"matching recent cached observer accepted");
        check(!MatchesCachedPresentation(observer.snapshot,native,900,3001),"stale cache rejected");
        native.displayTarget.epoch=8;check(!MatchesCachedPresentation(observer.snapshot,native,900,1000),"old target cache rejected");
        native.displayTarget.epoch=7;native.enabled=false;check(!MatchesCachedPresentation(observer.snapshot,native,900,1000),"disabled telemetry cache rejected");native.enabled=true;++scenarios;
        check(AllowedAttachment("ayarlar/dlssnr-amd.ini")&&AllowedAttachment("ayarlar/lemmylevni-lut.ini"),"Mochi and LUT settings allowed");
        check(AllowedAttachment("gunlukler/cokme-yigini.txt")&&!AllowedAttachment("gunlukler/opti_crash.dmp"),"only crash text allowed");++scenarios;

        const auto hash=HashText("abc");check(hash=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","full SHA256 vector");++scenarios;
        Budget budget;
        std::vector<Attachment> attachments{{"ayarlar/OptiScaler.ini",privateText,false,"Okundu"},
            {"gunlukler/OptiScaler.log","başlangıç\n"+privateText,false,"Okundu"}};
        data.faultEvidence=FaultEvidence::Report::Format(nullptr,privateText);
        attachments.push_back({"gunlukler/olay-kaydi.json",data.faultEvidence.dump(),false,"Okundu"});
        const auto archive=BuildArchive(data,attachments,redact,budget);
        auto zip=out/fs::path(u8"Türkçe rapor [1].zip");PublishArchive(zip,archive,budget);
        check(fs::file_size(zip)==archive.size(),"complete archive published");++scenarios;
        rejects([&]{PublishArchive(zip,archive,budget);},"existing report never overwritten");
        check(fs::file_size(zip)==archive.size(),"failed replacement preserves prior report");++scenarios;
        rejects([&]{ZipBuilder z;z.Add("../escape.txt","x");},"ZIP traversal rejected");
        rejects([&]{ZipBuilder z;z.Add("C:/escape.txt","x");},"absolute ZIP path rejected");
        rejects([&]{ZipBuilder z;z.Add("folder\\escape.txt","x");},"backslash path rejected");
        rejects([&]{ZipBuilder z;z.Add("a.txt","a");z.Add("a.txt","b");},"duplicate ZIP name rejected");++scenarios;
        rejects([&]{ZipBuilder z;z.Add("big.log",std::string(MaxAttachmentBytes+1,'a'));},"per-entry bound enforced");
        rejects([&]{ZipBuilder z;for(int i=0;i<9;++i)z.Add(std::to_string(i)+".log",std::string(MaxAttachmentBytes,'a'));z.Finish();},"archive overhead and total bound enforced");
        attachments.push_back({"private/anything.txt","secret",false,"Okundu"});
        rejects([&]{BuildArchive(data,attachments,redact,budget);},"attachment allowlist enforced");++scenarios;

        auto input=out/fs::path(u8"kaynak [şçğ]");fs::create_directories(input);
        auto large=input/"large.log";put(large,std::string(MaxAttachmentBytes+123,'x')+"\nFINAL\n");
        const auto read=ReadTextFile(large,MaxAttachmentBytes,true,budget);
        check(read.truncated && read.text.size()<=MaxAttachmentBytes && read.text.ends_with("FINAL\n"),"log tail bounded and useful");
        rejects([&]{ReadTextFile(large,MaxAttachmentBytes,false,budget);},"large settings not silently truncated");++scenarios;
        auto hashFile=input/"hash.bin";put(hashFile,std::string(100000,'q'));
        check(HashFile(hashFile,200000,budget)==HashText(std::string(100000,'q')),"whole file hashed across read chunks");
        rejects([&]{HashFile(hashFile,99999,budget);},"no prefix hash on size cap");++scenarios;
        auto utf16=input/"utf16.ini";
        put(utf16,std::string("\xff\xfeU\0s\0e\0r\0=\0M\0u\0s\0t\0a\0f\0a\0\r\0\n\0",30));
        const auto decoded=ReadTextFile(utf16,MaxAttachmentBytes,false,budget);
        check(decoded.text.find("User=Mustafa")!=std::string::npos,"UTF16 settings decoded before masking");++scenarios;
        put(input/"binary.log",std::string("a\0b",3));
        rejects([&]{ReadTextFile(input/"binary.log",1024,false,budget);},"unknown binary text skipped");++scenarios;
#ifndef _WIN32
        fs::create_symlink(hashFile,input/"alias.log");
        rejects([&]{ReadTextFile(input/"alias.log",1024,false,budget);},"final symlink rejected");
        fs::create_directory_symlink(input,out/"aliasdir");
        rejects([&]{ReadTextFile(out/"aliasdir"/"hash.bin",MaxAttachmentBytes,false,budget);},"parent symlink rejected");
        rejects([&]{PublishArchive(out/"aliasdir"/"unsafe.zip",archive,budget);},"output symlink parent rejected");++scenarios;
#endif
        JobGate gate;check(gate.TryStart(),"first job owns gate");check(!gate.TryStart(),"parallel job rejected");
        gate.Cancel();Budget cancelled(&gate);rejects([&]{PublishArchive(out/"cancelled.zip",archive,cancelled);},"cancelled job never published");
        check(!fs::exists(out/"cancelled.zip"),"cancel leaves no final");gate.Release();check(gate.TryStart(),"failure releases for retry");
        check(!gate.Cancelled(),"new job clears old cancel");gate.Release();++scenarios;
        Budget expired(nullptr,std::chrono::milliseconds(0));rejects([&]{BuildArchive(data,{},redact,expired);},"deadline stops operation");++scenarios;
        rejects([&]{PublishArchive(out/"missing"/"report.zip",archive,budget);},"missing output parent no partial publish");++scenarios;
        std::atomic<int> owners{0};std::barrier barrier(9);std::vector<std::thread> threads;
        for(int i=0;i<8;++i)threads.emplace_back([&]{barrier.arrive_and_wait();if(gate.TryStart())++owners;});
        barrier.arrive_and_wait();for(auto& t:threads)t.join();check(owners==1,"concurrent CAS gives one worker");gate.Release();++scenarios;
        for(const auto& entry:fs::directory_iterator(out))check(entry.path().extension()!=".tmp","temporary output cleaned");
        std::cout<<"PASS "<<scenarios<<" diagnostic scenarios; "<<assertions<<" assertions\n";return 0;
    }catch(const std::exception&e){std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}
}
#endif
