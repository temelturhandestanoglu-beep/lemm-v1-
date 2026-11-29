#pragma once
#include "DiagnosticReportFiles.h"
#include <TlHelp32.h>
#include <winver.h>
#include <memory>

namespace Lemmylevni::Diagnostics
{
struct ReportRequest
{
    ReportData data;
    fs::path moduleDirectory,executableDirectory,settingsPath,logPath;
    std::array<std::string,2> modelComparisons;
};
inline std::string Utf8(std::wstring_view value)
{
    if(value.empty())return {};
    const auto size=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,value.data(),static_cast<int>(value.size()),nullptr,0,nullptr,nullptr);
    if(size<=0)throw ReportError("Tanılama metni UTF-8 biçimine dönüştürülemedi.");
    std::string out(size,'\0');WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,value.data(),static_cast<int>(value.size()),out.data(),size,nullptr,nullptr);return out;
}
inline std::wstring Environment(const wchar_t* name)
{
    const auto size=GetEnvironmentVariableW(name,nullptr,0);if(!size||size>32768)return {};
    std::wstring value(size,L'\0');const auto got=GetEnvironmentVariableW(name,value.data(),size);
    if(!got||got>=size)return {};value.resize(got);return value;
}
inline void AddPrivate(Redactor& redactor,const std::wstring& value,const char* label)
{
    if(value.empty())return;redactor.AddLiteral(Utf8(value),label);
    for(const auto locale:{LOCALE_NAME_INVARIANT,L"tr-TR"})for(const DWORD mode:{LCMAP_LOWERCASE,LCMAP_UPPERCASE}){
        const int count=LCMapStringEx(locale,mode,value.data(),static_cast<int>(value.size()),nullptr,0,nullptr,nullptr,0);
        if(count<=0||count>32768)continue;std::wstring mapped(count,L'\0');
        if(LCMapStringEx(locale,mode,value.data(),static_cast<int>(value.size()),mapped.data(),count,nullptr,nullptr,0))
            redactor.AddLiteral(Utf8(mapped),label);
    }
}
inline Redactor PrivateValues()
{
    Redactor redactor;
    std::array<wchar_t,32768> name{};DWORD count=static_cast<DWORD>(name.size());
    if(GetUserNameW(name.data(),&count)&&count)AddPrivate(redactor,std::wstring(name.data(),count-1),"[KULLANICI]");
    count=static_cast<DWORD>(name.size());if(GetComputerNameW(name.data(),&count))AddPrivate(redactor,std::wstring(name.data(),count),"[BİLGİSAYAR]");
    AddPrivate(redactor,Environment(L"USERNAME"),"[KULLANICI]");
    AddPrivate(redactor,Environment(L"COMPUTERNAME"),"[BİLGİSAYAR]");
    for(const auto key:{L"USERPROFILE",L"APPDATA",L"LOCALAPPDATA",L"TEMP",L"TMP"})
        redactor.AddLiteral(Utf8(Environment(key)),"[KİŞİSEL KLASÖR]");
    redactor.AddLiteral(Utf8(Environment(L"HOMEDRIVE")+Environment(L"HOMEPATH")),"[KİŞİSEL KLASÖR]");
    return redactor;
}
inline std::string UtcTime(bool fileName=false)
{
    SYSTEMTIME now{};GetSystemTime(&now);std::array<char,64> text{};
    std::snprintf(text.data(),text.size(),fileName?"%04u%02u%02u-%02u%02u%02u":"%04u-%02u-%02uT%02u:%02u:%02uZ",
        now.wYear,now.wMonth,now.wDay,now.wHour,now.wMinute,now.wSecond);return text.data();
}
inline std::string FileVersion(const fs::path& path)
{
    DWORD ignored=0;const DWORD bytes=GetFileVersionInfoSizeW(path.c_str(),&ignored);
    if(!bytes||bytes>1024u*1024u)return "Doğrulanamadı";std::vector<std::uint8_t> data(bytes);
    if(!GetFileVersionInfoW(path.c_str(),0,bytes,data.data()))return "Doğrulanamadı";
    VS_FIXEDFILEINFO* info=nullptr;UINT size=0;
    if(!VerQueryValueW(data.data(),L"\\",reinterpret_cast<void**>(&info),&size)||size<sizeof(*info)||info->dwSignature!=0xfeef04bd)
        return "Doğrulanamadı";
    return std::to_string(HIWORD(info->dwFileVersionMS))+"."+std::to_string(LOWORD(info->dwFileVersionMS))+"."+
        std::to_string(HIWORD(info->dwFileVersionLS))+"."+std::to_string(LOWORD(info->dwFileVersionLS));
}
inline void AddComponent(ReportData& report,const std::string& label,const fs::path& path,const Budget& budget)
{
    budget.Check();ComponentIdentity result;result.name=label;
    try{
        // The reader denies writers/deletion for this disk hash. The report
        // explicitly does not call a disk hash a measurement of loaded memory.
        BoundedReader identity(path);result.bytes=identity.Size();
        result.sha256=HashFile(path,512ull*1024ull*1024ull,budget);
        result.version=FileVersion(path);result.status="Yüklenen modülün yolundaki disk dosyasının tamamı okundu";
    }catch(const ReportError& e){budget.Check();result.status=e.what();result.version="Doğrulanamadı";}
    report.components.push_back(std::move(result));
}
inline void LoadedComponents(ReportData& report,HMODULE self,const Budget& budget)
{
    budget.Check();std::array<wchar_t,32768> path{};
    const DWORD length=GetModuleFileNameW(self,path.data(),static_cast<DWORD>(path.size()));
    if(length&&length<path.size())AddComponent(report,"OptiScaler çekirdeği",fs::path(std::wstring(path.data(),length)),budget);
    else report.components.push_back({"OptiScaler çekirdeği","Doğrulanamadı",{},0,"Yüklenen modülün dosya yolu alınamadı"});
    FileHandle snapshot(CreateToolhelp32Snapshot(TH32CS_SNAPMODULE|TH32CS_SNAPMODULE32,GetCurrentProcessId()));
    if(snapshot.Get()==INVALID_HANDLE_VALUE){report.components.push_back({"Diğer sağlayıcılar","Doğrulanamadı",{},0,"Yüklenen modül listesi okunamadı"});return;}
    const std::array<const wchar_t*,5> wanted={L"MochizukiNrRuntime.dll",L"MFGUnlocker.asi",L"libxess_fg.dll",L"libxell.dll",L"neuralhub_host.dll"};
    std::array<unsigned,5> found{};MODULEENTRY32W entry{};entry.dwSize=sizeof(entry);unsigned scanned=0;
    if(Module32FirstW(snapshot.Get(),&entry))do{
        budget.Check();if(++scanned>4096)throw ReportError("Yüklenen modül listesi tanılama sınırını aşıyor.");
        for(std::size_t n=0;n<wanted.size();++n)if(_wcsicmp(entry.szModule,wanted[n])==0||(n==1&&_wcsicmp(entry.szModule,L"MFGUnlocker.dll")==0)){
            if(++found[n]>8)throw ReportError("Aynı sağlayıcının çok fazla modülü yüklü.");
            auto label=Utf8(entry.szModule);if(found[n]>1)label+=" ("+std::to_string(found[n])+")";
            AddComponent(report,label,fs::path(entry.szExePath),budget);break;
        }
    }while(Module32NextW(snapshot.Get(),&entry));
    for(std::size_t n=0;n<wanted.size();++n)if(!found[n])report.components.push_back({Utf8(wanted[n]),"Doğrulanamadı",{},0,"Bu süreçte yüklendiği gözlenmedi"});
}
inline void AddText(std::vector<Attachment>& attachments,const fs::path& path,const std::string& name,bool log,const Budget& budget)
{
    Attachment attachment;attachment.name=name;
    try{auto read=ReadTextFile(path,MaxAttachmentBytes,log,budget);attachment.text=std::move(read.text);attachment.truncated=read.truncated;attachment.status="Okundu";}
    catch(const ReportError& e){budget.Check();attachment.status=e.what();}
    attachments.push_back(std::move(attachment));
}
inline fs::path CollectAndWrite(ReportRequest& request,HMODULE self,const JobGate& gate)
{
    Budget budget(&gate);auto redactor=PrivateValues();LoadedComponents(request.data,self,budget);
    std::vector<Attachment> files;
    request.data.faultEvidence=FaultEvidence::Report::Collect(Utf8(FaultEvidence::CapturePath()));
    files.push_back({"gunlukler/olay-kaydi.json",request.data.faultEvidence.dump(-1,' ',false,Json::error_handler_t::replace),false,"Okundu"});
    const auto settings=request.settingsPath.empty()?request.moduleDirectory/L"OptiScaler.ini":
        request.settingsPath.is_absolute()?request.settingsPath:request.moduleDirectory/request.settingsPath;
    const auto log=request.logPath.empty()?request.moduleDirectory/L"OptiScaler.log":
        request.logPath.is_absolute()?request.logPath:request.executableDirectory/request.logPath;
    AddText(files,settings,"ayarlar/etkin-ayarlar.ini",false,budget);
    AddText(files,request.moduleDirectory/L"dlssnr-amd.ini","ayarlar/dlssnr-amd.ini",false,budget);
    AddText(files,request.moduleDirectory/L"lemmylevni-lut.ini","ayarlar/lemmylevni-lut.ini",false,budget);
    AddText(files,log,"gunlukler/etkin-gunluk.log",true,budget);
    auto mochiLog=request.moduleDirectory/L"mochizuki_nr.log";
    std::error_code ec;if(!fs::exists(mochiLog,ec))mochiLog=request.executableDirectory/L"mochizuki_nr.log";
    AddText(files,mochiLog,"gunlukler/mochizuki_nr.log",true,budget);
    for(const auto name:{"components.json","runtime-manifest.json","SOURCE_REVISION","SHA256SUMS.txt"})
        AddText(files,request.moduleDirectory/fs::path(name),"kimlik/"+std::string(name),false,budget);
    std::array<wchar_t,32768> temp{};const DWORD tempCount=GetTempPathW(static_cast<DWORD>(temp.size()),temp.data());
    if(tempCount&&tempCount<temp.size())AddText(files,fs::path(temp.data())/(L"opti_crash_stack_"+std::to_wstring(GetCurrentProcessId())+L".txt"),
        "gunlukler/cokme-yigini.txt",true,budget);
    // Dumps contain arbitrary process memory and are deliberately not in the
    // text allowlist. Only this process's masked stack text is eligible.
    for(std::size_t n=0;n<request.modelComparisons.size();++n)
        if(!request.modelComparisons[n].empty())files.push_back({n==0?"olcum/model-A.json":"olcum/model-B.json",request.modelComparisons[n],false,"Okundu"});
    const auto archive=BuildArchive(request.data,files,redactor,budget);budget.Check();
    const auto directory=request.moduleDirectory/L"Lemmylevni-Raporlar";
    PinnedParents directoryParent(directory);
    if(!CreateDirectoryW(directory.c_str(),nullptr)&&GetLastError()!=ERROR_ALREADY_EXISTS)
        throw ReportError("Lemmylevni-Raporlar klasörü oluşturulamadı. Oyun klasörüne yazma iznini denetleyin.");
    const auto destination=directory/("Lemmylevni-Tanilama-"+UtcTime(true)+"-"+std::to_string(GetCurrentProcessId())+"-"+std::to_string(GetTickCount64())+".zip");
    PublishArchive(destination,archive,budget);return destination;
}

struct WorkerView {bool running=false;std::string message;fs::path output;};
struct WorkerState
{
    JobGate gate;
    std::mutex mutex;
    FileHandle thread;
    std::string message;
    fs::path output;
};
inline WorkerState ReportWorker;
struct WorkerJob {ReportRequest request;HMODULE module=nullptr;};
inline DWORD WINAPI ReportThread(void* raw)
{
    HMODULE module=nullptr;
    {
        std::unique_ptr<WorkerJob> job(static_cast<WorkerJob*>(raw));module=job->module;
        try{
            std::string message;fs::path output;
            try{output=CollectAndWrite(job->request,module,ReportWorker.gate);message="Tanılama ZIP dosyası oluşturuldu.";}
            catch(const ReportError& error){message=error.what();}
            catch(...){message="Tanılama raporu oluşturulamadı; tamamlanmamış dosya yayımlanmadı.";}
            std::lock_guard lock(ReportWorker.mutex);ReportWorker.message=std::move(message);ReportWorker.output=std::move(output);
        }catch(...){/* Even an allocation failure while reporting must release the job and DLL reference. */}
        ReportWorker.gate.Release();
    }
    // All C++ locals and owned request data are gone before the last module
    // reference is released. Never return through unloaded DLL code.
    FreeLibraryAndExitThread(module,0);
}
inline bool StartReport(ReportRequest request)
{
    std::lock_guard lock(ReportWorker.mutex);
    if(ReportWorker.thread){
        if(WaitForSingleObject(ReportWorker.thread.Get(),0)!=WAIT_OBJECT_0)return false;
        ReportWorker.thread.Close();
    }
    if(!ReportWorker.gate.TryStart())return false;
    HMODULE module=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,reinterpret_cast<LPCWSTR>(&ReportThread),&module)){
        ReportWorker.gate.Release();ReportWorker.message="Tanılama işçisi için modül ömrü güvenceye alınamadı.";return false;
    }
    const auto release=[&]{if(module){FreeLibrary(module);module=nullptr;}ReportWorker.gate.Release();};
    try{
        auto job=std::make_unique<WorkerJob>();job->request=std::move(request);job->module=module;
        ReportWorker.message="Tanılama raporu hazırlanıyor...";ReportWorker.output.clear();
        // The held mutex stops an immediately completing worker from publishing
        // before its handle is installed. The caller never waits for the job.
        HANDLE thread=CreateThread(nullptr,0,ReportThread,job.get(),0,nullptr);
        if(!thread){release();ReportWorker.message="Tanılama işçisi başlatılamadı.";return false;}
        ReportWorker.thread=FileHandle(thread);job.release();return true;
    }catch(...){release();try{ReportWorker.message="Tanılama isteği için bellek ayrılamadı.";}catch(...){}return false;}
}
inline WorkerView ReportStatus()
{
    std::lock_guard lock(ReportWorker.mutex);WorkerView view;
    view.running=ReportWorker.thread&&WaitForSingleObject(ReportWorker.thread.Get(),0)!=WAIT_OBJECT_0;
    view.message=ReportWorker.message;view.output=ReportWorker.output;return view;
}
inline void CancelReport(){ReportWorker.gate.Cancel();}
} // namespace Lemmylevni::Diagnostics
