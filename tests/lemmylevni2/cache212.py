"""Compile the actual NR cache reader/writer and ACO pipeline path with a counting Vulkan driver."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
binary = (ROOT/'third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp').read_text(encoding='utf-8')
interpose = (ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/mz_interpose.cpp').read_text(encoding='utf-8')


def extract(src, start, end):
    pos = src.index(start)
    return src[pos:src.index(end, pos)]


prefix = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>
namespace fs = std::filesystem;
namespace nr::u8 {
bool refuse=false;
fs::path path(const std::string& p){return p;}
FILE* fopen(const std::string& p,const char* m){return std::fopen(p.c_str(),m);}
int rename(const std::string& a,const std::string& b){return refuse ? -1 : std::rename(a.c_str(),b.c_str());}
int remove(const std::string& a){return std::remove(a.c_str());}
}
namespace pal {
using Bytes=std::vector<uint8_t>;
uint64_t hash(const void* data,size_t count){
    auto* p=static_cast<const uint8_t*>(data);
    uint64_t h=14695981039346656037ull;
    while(count--) {h^=*p++;h*=1099511628211ull;}
    return h;
}
}
constexpr unsigned VK_MAX_PIPELINE_BINARY_KEY_SIZE_KHR=32;
struct VkPipelineBinaryKeyKHR {unsigned type=0,keySize=0; uint8_t key[32]{};};
"""
io = extract(binary, '// An imported binary kept', 'inline VkPipeline import_pipeline(')
io_test = r"""
int main(){
    VkPipelineBinaryKeyKHR key{}; key.keySize=16; key.key[0]=7;
    const pal::Bytes original{1,4,7,10};
    pal::Bytes read;
    save_cached("model.nrb",key,original);
    assert(load_cached("model.nrb",key,read) && read==original);
    nr::u8::refuse=true;
    save_cached("model.nrb",key,{2,2,2});
    assert(load_cached("model.nrb",key,read) && read==original);
    nr::u8::refuse=false;
    assert(!fs::exists("model.nrb.tmp"));
    { std::ofstream extra("model.nrb",std::ios::binary|std::ios::app); extra.put('x'); }
    assert(!load_cached("model.nrb",key,read));
    save_cached("model.nrb",key,original);
    auto size=fs::file_size("model.nrb");
    fs::resize_file("model.nrb",size-1);
    assert(!load_cached("model.nrb",key,read));
    save_cached("model.nrb",key,original);
    { std::fstream file("model.nrb",std::ios::binary|std::ios::in|std::ios::out);
      file.seekp(12+32); uint64_t bad=64u*1024*1024;file.write(reinterpret_cast<char*>(&bad),8); }
    read={};
    assert(!load_cached("model.nrb",key,read) && read.empty());
    puts("NRAC: failed replacement preserved old file, trailing/truncated/inflated records rejected");
}
"""


def test(source):
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'test.cpp').write_text(source,encoding='utf-8')
        subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','test.cpp','-o','test'],cwd=folder,check=True)
        subprocess.run([str(folder/'test')],cwd=folder,check=True)


test(prefix + io + io_test)

driver = r"""
namespace nr { void logf(const char*,...) {} }
using VkDevice=int; using VkResult=int; using VkShaderModule=int;
using VkPipeline=int; using VkPipelineCache=int;
enum {VK_SUCCESS=0, VK_ERROR_OUT_OF_HOST_MEMORY=-1,VK_ERROR_OUT_OF_DEVICE_MEMORY=-2,VK_ERROR_DEVICE_LOST=-4,
      VK_STRUCTURE_TYPE_PIPELINE_CREATE_FLAGS_2_CREATE_INFO_KHR=2,VK_STRUCTURE_TYPE_PIPELINE_BINARY_INFO_KHR=3,
      VK_PIPELINE_CREATE_DERIVATIVE_BIT=8,VK_STRUCTURE_TYPE_PIPELINE_BINARY_KEY_KHR=5,
      VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO=6};
struct VkBaseInStructure { int sType; VkBaseInStructure* pNext; };
struct VkComputePipelineCreateInfo {
    struct { int module=23; const char* pName="main"; void* pSpecializationInfo=nullptr; } stage;
    const void* pNext=nullptr;
    unsigned flags=0;
};
struct VkShaderModuleCreateInfo { int type; size_t codeSize=0; const uint32_t* pCode=nullptr; };
struct VkFailure : std::runtime_error { int result; VkFailure(int r):std::runtime_error("driver"),result(r){} };
int failImport=0, made=0, dropped=0, captures=0, imports=0;
uint64_t gpu=1;
uint32_t pushBase=1;
bool native=false;
uint32_t code[]={0,0,0,0,0,(6u<<16)|16,0,17,8,4,1};
namespace pal {
Bytes shell{1,2,3,4}, record{5,6,7,8};
struct Record {
    uint64_t spv_hash=hash(code,sizeof code);
    uint32_t mach=4;
    static Record parse(const Bytes&) {return {};}
};
void require(bool value,const char*) {assert(value);}
bool is_gfx103(uint32_t) {return false;}
Bytes load(const std::string& file){return file.ends_with(".spv") ? shell:record;}
Bytes synthesize(Record,uint32_t,uint32_t,std::array<uint32_t,3>,uint32_t){assert(false);return {};}
Bytes splice(const Bytes& input,Record,uint32_t,std::array<uint32_t,3>){return input;}
}
struct Functions { explicit Functions(int) {} };
struct DeviceCode {uint32_t mach=4,key_size=16,push_base=pushBase;};
DeviceCode device_code(Functions&, int,const VkComputePipelineCreateInfo&,uint32_t){return {};}
std::string keyname(uint64_t){return "record";}
bool enabled(int){return true;}
bool native_shell(const std::string&){return native;}
bool gfx11_bundle(const std::string&){return false;}
std::string alias_of(const std::string&){return "";}
std::vector<std::string> shell_dirs(){return {"."};}
std::string cache_dir(){return "cache";}
uint64_t identity(){return gpu;}
void check(int r,const char*){assert(!r);}
int vkCreateShaderModule(int,const VkShaderModuleCreateInfo*,void*,int* out){++made;*out=33;return 0;}
void vkDestroyShaderModule(int,int,void*){++dropped;}
int vkCreateComputePipelines(int,int,int,const VkComputePipelineCreateInfo*,void*,int* out){*out=44;return 0;}
pal::Bytes capture_binary(Functions&,int,const VkComputePipelineCreateInfo& ci,VkPipelineBinaryKeyKHR& key){
    assert(ci.stage.module==33); ++captures; key.keySize=16; return {5,6,7,9};
}
VkPipeline import_pipeline(Functions&,int,const VkComputePipelineCreateInfo&,const VkPipelineBinaryKeyKHR&,const pal::Bytes&){
    ++imports;
    if (int e=failImport) {failImport=0; throw VkFailure(e);}
    return 44;
}
"""
exercise = r"""
int main(){
    fs::create_directory("cache");
    // 2.1.13 reads the selected template directly into aligned storage on its first open.
    auto writeShell=[] {
        std::ofstream out("g.spv",std::ios::binary|std::ios::trunc);
        out.write(reinterpret_cast<const char*>(pal::shell.data()),pal::shell.size());
        assert(out);
    };
    writeShell();
    CacheWork work; cacheWork=&work;
    unsigned push=12;
    auto run=[&] {
        int out=0;
        assert(create_aco(1,2,{},".","g.spv",code,sizeof code,&out,push)==0 && out==44);
        assert(made==dropped);
    };
    run();
    assert(captures==1 && made==1 && work.misses==1 && work.saved==1);
    const auto file=fs::directory_iterator("cache")->path();
    for(int i=0;i<256;++i)run();
    assert(captures==1 && made==1 && imports==257 && work.hits==256 && work.hitBytes==1024);
    // Mutating the key alone used to escape the payload checksum. Rebuild once, then reuse.
    {std::fstream f(file,std::ios::in|std::ios::out|std::ios::binary); f.seekg(12);
     const auto byte=f.get(); f.seekp(12); f.put(char(byte^1));}
    run(); run();
    assert(captures==2 && work.invalid==1 && work.hits==257);
    failImport=-100; run();
    assert(work.rejected==1 && captures==3);
    for(int e : {-1,-2,-4}) {
        failImport=e;
        try { run(); assert(false); } catch (const VkFailure& failure) { assert(failure.result==e); }
        assert(captures==3 && work.rejected==1);
    }
    // GPU/driver identity, layout, push size, template, record and workgroup invalidate independently.
    ++gpu; run(); ++pushBase; run(); ++push; run(); ++pal::shell.front(); writeShell(); run(); ++pal::record.front(); run();
    ++code[10]; run();
    assert(captures==9 && work.misses==7 && work.rebuilt==9 && work.saved==9);
    run(); assert(work.hits==258);
    ++push; nr::u8::refuse=true; run();
    assert(work.writeFailed==1 && work.saved==9 && work.rebuilt==10);
    for(const auto& entry:fs::directory_iterator("cache"))assert(entry.path().extension()==".nrb");
    native=true; run();
    assert(made==11 && captures==10 && work.hits==258);
    puts("ACO: 256 consecutive hits, no new template modules, six invalidations, rejection recovery, OOM/device loss");
}
"""
hot = extract(binary, 'inline bool try_cached(', '// The FP16 networks')
start = binary.rindex('inline VkResult create_aco(')
route = binary[start:binary.index('inline VkResult create_or_default(',start)]
test(prefix + io + driver + hot + route + exercise)

native = r"""
constexpr int VK_PIPELINE_CACHE_HEADER_VERSION_ONE=1, VK_UUID_SIZE=16;
struct VkPhysicalDeviceProperties {uint32_t vendorID=0x1002,deviceID=42; uint8_t pipelineCacheUUID[16]={1,2};};
struct VkPipelineCacheHeaderVersionOne {
    uint32_t headerSize=32,headerVersion=1,vendorID=0x1002,deviceID=42;
    uint8_t pipelineCacheUUID[16]={1,2};
};
struct WIN32_FILE_ATTRIBUTE_DATA {uint32_t nFileSizeHigh=0,nFileSizeLow=0;};
constexpr int GetFileExInfoStandard=0;
bool GetFileAttributesExW(const wchar_t*,int,WIN32_FILE_ATTRIBUTE_DATA* a){
    a->nFileSizeLow=fs::file_size("cache");return true;
}
FILE* _wfopen(const wchar_t*,const wchar_t*){return std::fopen("cache","rb");}
"""
validate = extract(interpose,'bool UsableCache(', '// Through a temporary')
checks = r"""
int main(){
    VkPhysicalDeviceProperties gpu; VkPipelineCacheHeaderVersionOne h;
    char bytes[64]{};
    auto valid=[&]{std::memcpy(bytes+1,&h,sizeof h);return UsableCache(bytes+1,63,gpu);};
    assert(valid() && !UsableCache(bytes+1,32,gpu) && !UsableCache(nullptr,63,gpu));
    ++h.headerSize;assert(!valid());--h.headerSize;
    ++h.headerVersion;assert(!valid());--h.headerVersion;
    ++gpu.vendorID;assert(!valid());--gpu.vendorID;
    ++gpu.deviceID;assert(!valid());--gpu.deviceID;
    ++gpu.pipelineCacheUUID[15];assert(!valid());
    std::string data(32769,'a');std::ofstream("cache",std::ios::binary).write(data.data(),data.size());
    assert(CacheMatchesFile(L"",data.data(),data.size()));
    data.back()='b';assert(!CacheMatchesFile(L"",data.data(),data.size()));
    puts("Native: unaligned v1 header accepted, wrong GPU/driver/UUID and same-size stale payload detected");
}
"""
test(prefix + native + validate + checks)
