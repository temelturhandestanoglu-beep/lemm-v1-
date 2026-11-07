#pragma once
#include "DiagnosticReport.h"
#include <filesystem>
#include <system_error>
#ifdef _WIN32
#include <Windows.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

namespace Lemmylevni::Diagnostics
{
namespace fs=std::filesystem;
class FileHandle
{
public:
#ifdef _WIN32
    using Native=HANDLE;inline static const Native Invalid=INVALID_HANDLE_VALUE;
#else
    using Native=int;inline static constexpr Native Invalid=-1;
#endif
private:
    Native handle=Invalid;
public:
    explicit FileHandle(Native value=Invalid):handle(value){}
    ~FileHandle(){Close();}
    FileHandle(const FileHandle&)=delete;
    FileHandle& operator=(const FileHandle&)=delete;
    FileHandle(FileHandle&& other) noexcept:handle(other.handle){other.handle=Invalid;}
    FileHandle& operator=(FileHandle&& other) noexcept {if(this!=&other){Close();handle=other.handle;other.handle=Invalid;}return *this;}
    Native Get() const{return handle;}
    explicit operator bool()const{return handle!=Invalid;}
    void Close(){if(handle!=Invalid){
#ifdef _WIN32
        CloseHandle(handle);
#else
        close(handle);
#endif
        handle=Invalid;}}
};

// Every parent is opened without following links. On Windows its handle also
// denies deletion/renaming until the operation ends. Network/removable paths
// are excluded so this user-triggered job does not wait on a remote share.
class PinnedParents
{
    fs::path full;
    std::vector<FileHandle> parents;
public:
    explicit PinnedParents(const fs::path& path) {
        if(path.empty())throw ReportError("Tanılama dosya yolu boş.");
        std::error_code ec;full=fs::absolute(path,ec).lexically_normal();
        if(ec||!full.has_filename()||full.filename()=="."||full.filename()=="..")throw ReportError("Tanılama dosya yolu geçersiz.");
        std::size_t count=0;
#ifdef _WIN32
        const auto root=full.root_path();const auto native=full.native();
        if(native.size()>32700||native.size()<3||native[1]!=L':'||native[0]==L'\\'||native.find(L':',2)!=std::wstring::npos)
            throw ReportError("Yalnız yerel tanılama dosyaları kullanılabilir.");
        const UINT type=GetDriveTypeW(root.c_str());
        if(type!=DRIVE_FIXED&&type!=DRIVE_RAMDISK)throw ReportError("Tanılama yolu yerel sabit diskte değil.");
        auto open=[&](const fs::path& p){
            FileHandle h(CreateFileW(p.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,
                FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
            BY_HANDLE_FILE_INFORMATION info{};
            if(!h||!GetFileInformationByHandle(h.Get(),&info)||!(info.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)||
                (info.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT))throw ReportError("Tanılama klasörü bağlantı içeriyor veya açılamıyor.");
            parents.push_back(std::move(h));};
        fs::path current=root;open(current);
        for(const auto& part:full.parent_path().relative_path()){
            if(++count>128)throw ReportError("Tanılama yolu çok derin.");current/=part;open(current);}
#else
        FileHandle first(open("/",O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW));
        if(!first)throw ReportError("Tanılama kök klasörü açılamadı.");parents.push_back(std::move(first));
        for(const auto& part:full.parent_path().relative_path()){
            if(++count>128)throw ReportError("Tanılama yolu çok derin.");
            FileHandle next(openat(parents.back().Get(),part.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW));
            if(!next)throw ReportError("Tanılama klasörü bağlantı içeriyor veya açılamıyor.");parents.push_back(std::move(next));}
#endif
    }
    const fs::path& Full()const{return full;}
    FileHandle::Native Parent()const{return parents.back().Get();}
};
class BoundedReader
{
    PinnedParents parents;
    FileHandle file;
    std::uint64_t size=0;
public:
    explicit BoundedReader(const fs::path& path,bool liveLog=false):parents(path){
#ifdef _WIN32
        file=FileHandle(CreateFileW(parents.Full().c_str(),GENERIC_READ,FILE_SHARE_READ|(liveLog?FILE_SHARE_WRITE:0),nullptr,
            OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT|FILE_FLAG_SEQUENTIAL_SCAN,nullptr));
        BY_HANDLE_FILE_INFORMATION info{};LARGE_INTEGER length{};
        if(!file||GetFileType(file.Get())!=FILE_TYPE_DISK||!GetFileInformationByHandle(file.Get(),&info)||
            (info.dwFileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))||!GetFileSizeEx(file.Get(),&length)||length.QuadPart<0)
            throw ReportError("Tanılama dosyası normal dosya değil veya okunamıyor.");
        size=static_cast<std::uint64_t>(length.QuadPart);
#else
        (void)liveLog;file=FileHandle(openat(parents.Parent(),parents.Full().filename().c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK));
        struct stat st{};if(!file||fstat(file.Get(),&st)||!S_ISREG(st.st_mode)||st.st_size<0)
            throw ReportError("Tanılama dosyası normal dosya değil veya okunamıyor.");size=static_cast<std::uint64_t>(st.st_size);
#endif
    }
    std::uint64_t Size()const{return size;}
    void Seek(std::uint64_t offset){
#ifdef _WIN32
        LARGE_INTEGER position{};position.QuadPart=static_cast<LONGLONG>(offset);
        if(!SetFilePointerEx(file.Get(),position,nullptr,FILE_BEGIN))throw ReportError("Tanılama dosyası konumlandırılamadı.");
#else
        if(lseek(file.Get(),static_cast<off_t>(offset),SEEK_SET)<0)throw ReportError("Tanılama dosyası konumlandırılamadı.");
#endif
    }
    void Read(char* destination,std::size_t bytes,const Budget& budget){
        while(bytes){budget.Check();const auto block=(std::min)(bytes,std::size_t(65536));
#ifdef _WIN32
            DWORD got=0;if(!ReadFile(file.Get(),destination,static_cast<DWORD>(block),&got,nullptr)||!got)
                throw ReportError("Tanılama dosyası okuma sırasında değişti veya okunamadı.");
#else
            const auto got=read(file.Get(),destination,block);if(got<=0)
                throw ReportError("Tanılama dosyası okuma sırasında değişti veya okunamadı.");
#endif
            destination+=got;bytes-=static_cast<std::size_t>(got);}
    }
};
inline void AppendUtf8(std::string& out,std::uint32_t value){
    if(value<0x80)out+=static_cast<char>(value);
    else if(value<0x800){out+=static_cast<char>(0xc0|(value>>6));out+=static_cast<char>(0x80|(value&63));}
    else if(value<0x10000){out+=static_cast<char>(0xe0|(value>>12));out+=static_cast<char>(0x80|((value>>6)&63));out+=static_cast<char>(0x80|(value&63));}
    else {out+=static_cast<char>(0xf0|(value>>18));out+=static_cast<char>(0x80|((value>>12)&63));out+=static_cast<char>(0x80|((value>>6)&63));out+=static_cast<char>(0x80|(value&63));}
}
inline bool ValidUtf8Text(std::string_view text){
    for(std::size_t at=0;at<text.size();){
        const auto c=static_cast<unsigned char>(text[at++]);
        if(c<0x80){if(c==0||(c<32&&c!='\r'&&c!='\n'&&c!='\t'))return false;continue;}
        unsigned count=0;std::uint32_t value=0,minimum=0;
        if(c>=0xc2&&c<=0xdf){count=1;value=c&31;minimum=0x80;}
        else if(c>=0xe0&&c<=0xef){count=2;value=c&15;minimum=0x800;}
        else if(c>=0xf0&&c<=0xf4){count=3;value=c&7;minimum=0x10000;}else return false;
        if(count>text.size()-at)return false;
        while(count--){const auto next=static_cast<unsigned char>(text[at++]);if((next&0xc0)!=0x80)return false;value=(value<<6)|(next&63);}
        if(value<minimum||value>0x10ffff||(value>=0xd800&&value<=0xdfff))return false;
    }return true;
}
inline std::string DecodeText(std::string bytes){
    if(bytes.size()>=2&&((static_cast<unsigned char>(bytes[0])==0xff&&static_cast<unsigned char>(bytes[1])==0xfe)||
        (static_cast<unsigned char>(bytes[0])==0xfe&&static_cast<unsigned char>(bytes[1])==0xff))){
        if(bytes.size()%2)throw ReportError("Tanılama metninin UTF-16 kodlaması bozuk.");
        const bool little=static_cast<unsigned char>(bytes[0])==0xff;std::string out;
        const auto word=[&](std::size_t at){const auto a=static_cast<unsigned char>(bytes[at]),b=static_cast<unsigned char>(bytes[at+1]);return little?unsigned(a)|(unsigned(b)<<8):(unsigned(a)<<8)|unsigned(b);};
        for(std::size_t at=2;at<bytes.size();at+=2){std::uint32_t cp=word(at);
            if(cp>=0xd800&&cp<=0xdbff){if(at+3>=bytes.size())throw ReportError("Tanılama metninin UTF-16 kodlaması bozuk.");const auto low=word(at+2);
                if(low<0xdc00||low>0xdfff)throw ReportError("Tanılama metninin UTF-16 kodlaması bozuk.");cp=0x10000+((cp-0xd800)<<10)+(low-0xdc00);at+=2;}
            else if(cp>=0xdc00&&cp<=0xdfff)throw ReportError("Tanılama metninin UTF-16 kodlaması bozuk.");
            AppendUtf8(out,cp);if(out.size()>MaxAttachmentBytes)throw ReportError("Dönüştürülen tanılama metni boyut sınırını aşıyor.");}
        bytes=std::move(out);
    }else if(bytes.size()>=3&&bytes.compare(0,3,"\xef\xbb\xbf")==0)bytes.erase(0,3);
    if(!ValidUtf8Text(bytes))throw ReportError("Tanılama dosyası desteklenen UTF-8 veya UTF-16 metin değil.");return bytes;
}
struct ReadText {std::string text;bool truncated=false;};
inline ReadText ReadTextFile(const fs::path& path,std::size_t cap,bool tail,const Budget& budget){
    budget.Check();if(!cap||cap>MaxAttachmentBytes)throw ReportError("Tanılama okuma sınırı geçersiz.");
    BoundedReader reader(path,tail);const auto size=reader.Size();
    if(size>cap&&!tail)throw ReportError("Tanılama dosyası boyut sınırını aşıyor; eklenmedi.");
    ReadText result;result.truncated=size>cap;const auto count=static_cast<std::size_t>((std::min)(size,std::uint64_t(cap)));
    if(result.truncated){char prefix[2]{};reader.Read(prefix,2,budget);
        if(static_cast<unsigned char>(prefix[0])==0xff||static_cast<unsigned char>(prefix[0])==0xfe)
            throw ReportError("Büyük UTF-16 günlüğü güvenli sınır içinde alınamadı; eklenmedi.");
        reader.Seek(size-count);}
    result.text.resize(count);reader.Read(result.text.data(),count,budget);
    if(result.truncated){const auto newline=result.text.find('\n');result.text.erase(0,newline==std::string::npos?result.text.size():newline+1);}
    result.text=DecodeText(std::move(result.text));return result;
}
inline std::string HashFile(const fs::path& path,std::uint64_t cap,const Budget& budget){
    budget.Check();BoundedReader reader(path);auto left=reader.Size();
    if(left>cap)throw ReportError("Bileşen dosyası kimlik okuma sınırını aşıyor; kısmi SHA üretilmedi.");
    nr::experimental::Sha256 hash;std::array<char,65536> buffer{};
    while(left){const auto bytes=static_cast<std::size_t>((std::min)(left,std::uint64_t(buffer.size())));reader.Read(buffer.data(),bytes,budget);
        hash.update(reinterpret_cast<const std::uint8_t*>(buffer.data()),bytes);left-=bytes;}
    budget.Check();return hash.hex();
}
inline void PublishArchive(const fs::path& destination,const std::vector<std::uint8_t>& archive,const Budget& budget){
    budget.Check();if(archive.empty()||archive.size()>MaxArchiveBytes)throw ReportError("Tanılama ZIP boyutu geçersiz.");
    PinnedParents parents(destination);static std::atomic<std::uint64_t> sequence{0};
#ifdef _WIN32
    const auto id=GetCurrentProcessId();
#else
    const auto id=getpid();
#endif
    const auto leaf=parents.Full().filename().native();
    auto temporary=parents.Full();temporary+=".part-"+std::to_string(id)+"-"+std::to_string(++sequence)+".tmp";
    FileHandle file;
#ifdef _WIN32
    file=FileHandle(CreateFileW(temporary.c_str(),GENERIC_WRITE|DELETE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr));
#else
    file=FileHandle(openat(parents.Parent(),temporary.filename().c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600));
#endif
    if(!file)throw ReportError("Tanılama geçici dosyası oluşturulamadı.");
    bool published=false;
    try{
        std::size_t at=0;
        while(at<archive.size()){budget.Check();const auto block=(std::min)(archive.size()-at,std::size_t(65536));
#ifdef _WIN32
            DWORD written=0;if(!WriteFile(file.Get(),archive.data()+at,static_cast<DWORD>(block),&written,nullptr)||!written)
                throw ReportError("Tanılama ZIP dosyası yazılamadı.");
#else
            const auto written=write(file.Get(),archive.data()+at,block);if(written<=0)throw ReportError("Tanılama ZIP dosyası yazılamadı.");
#endif
            at+=static_cast<std::size_t>(written);}
#ifdef _WIN32
        if(!FlushFileBuffers(file.Get()))throw ReportError("Tanılama ZIP dosyası diske kaydedilemedi.");
        budget.Check();const auto& name=parents.Full().native();const auto nameBytes=name.size()*sizeof(wchar_t);
        std::vector<std::uint8_t> storage(offsetof(FILE_RENAME_INFO,FileName)+nameBytes);
        auto* rename=reinterpret_cast<FILE_RENAME_INFO*>(storage.data());rename->ReplaceIfExists=FALSE;rename->RootDirectory=nullptr;
        rename->FileNameLength=static_cast<DWORD>(nameBytes);std::memcpy(rename->FileName,name.data(),nameBytes);
        if(!SetFileInformationByHandle(file.Get(),FileRenameInfo,rename,static_cast<DWORD>(storage.size())))
            throw ReportError("Tanılama ZIP dosyası yayımlanamadı; var olan dosya değiştirilmedi.");
#else
        if(fsync(file.Get()))throw ReportError("Tanılama ZIP dosyası diske kaydedilemedi.");budget.Check();
        if(linkat(parents.Parent(),temporary.filename().c_str(),parents.Parent(),leaf.c_str(),0))
            throw ReportError("Tanılama ZIP dosyası yayımlanamadı; var olan dosya değiştirilmedi.");
        unlinkat(parents.Parent(),temporary.filename().c_str(),0);fsync(parents.Parent());
#endif
        published=true;
    }catch(...){
#ifdef _WIN32
        FILE_DISPOSITION_INFO disposition{TRUE};SetFileInformationByHandle(file.Get(),FileDispositionInfo,&disposition,sizeof(disposition));
#else
        unlinkat(parents.Parent(),temporary.filename().c_str(),0);
#endif
        throw;
    }
    (void)published;
}
} // namespace Lemmylevni::Diagnostics
