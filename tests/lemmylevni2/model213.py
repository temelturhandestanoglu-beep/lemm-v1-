"""CPU rehearsal of ACO input loading and native prewarm manifest generation, with I/O counters."""
import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here.parents[1]
aco = (root / 'third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp').read_text()
native = (root / 'OptiScaler/dlssnr/backend/mochizuki_runtime/mz_interpose.cpp').read_text()
# Reuse the counting Vulkan driver. Do not import the 2.1.12 test or run it twice.
fixture = ast.parse((here / 'cache212.py').read_text())
parts = {n.targets[0].id: n.value.value for n in fixture.body
         if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}


def extract(src, start, end):
    pos = src.index(start)
    return src[pos:src.index(end, pos)]


prefix = parts['prefix'] + r"""
#include <map>
#include <unordered_set>
#include <memory>
#include <stdexcept>
#include <utility>
#include <strings.h>
int opens=0, copies=0;
struct Stream : std::ifstream {
    Stream(fs::path path, std::ios::openmode mode):std::ifstream(path,mode) {
        if (*this && path.extension()==".spv") ++opens;
    }
};
void* counted(void* dst,const void* src,size_t n) {
    copies += n>=256;
    return std::memcpy(dst,src,n);
}
"""
driver = parts['driver'].replace('return file.ends_with(".spv") ? shell:record;', r"""
    if(!file.ends_with(".spv"))return record;
    Stream input(file,std::ios::binary|std::ios::ate);assert(input);
    Bytes bytes(static_cast<size_t>(input.tellg()));input.seekg(0);
    input.read(reinterpret_cast<char*>(bytes.data()),bytes.size());assert(input);return bytes;
""").replace('void require(bool value,const char*) {assert(value);}',
             'void require(bool value,const char* why) {if(!value)throw std::runtime_error(why);}')
driver = driver.replace('std::string alias_of(const std::string&){return "";}',
                        'std::string alias_of(const std::string&){return "alternate.spv";}')
io = extract(aco, '// An imported binary kept', 'inline VkPipeline import_pipeline(')
hot = extract(aco, 'inline bool try_cached(', '// The FP16 networks')
route = aco[aco.rindex('inline VkResult create_aco('):aco.index('inline VkResult create_or_default(')]
exercise = r"""
int main(int argc,char**){
    fs::create_directory("cache");
    auto write=[](int count,unsigned char value){
        std::ofstream f("g.spv",std::ios::binary|std::ios::trunc);
        f << std::string(count,static_cast<char>(value));
    };
    auto run=[]{
        int out=0;
        assert(create_aco(1,2,{},".","g.spv",code,sizeof code,&out,12)==0 && out==44);
        assert(made==dropped);
    };
    CacheWork work; cacheWork=&work;
    if(argc>1){
        // A new process reopens the existing NRAC and observes a same-size replacement.
        run();
        assert(work.hits==1 && !captures);
        write(4096,99);
        run();
        assert(work.misses==1 && captures==1);
        run();
        assert(work.hits==2 && captures==1);
        auto temporal=[]{
            int out=0;
            assert(create_aco(1,2,{},".","temporal_g.spv",code,sizeof code,&out,12)==0 && out==44);
        };
        fs::rename("g.spv","alternate.spv");
        temporal();
        assert(work.hits==3 && captures==1);
        write(4096,0);
        fs::rename("g.spv","temporal_g.spv");
        temporal();
        assert(work.hits==4 && captures==1);
        fs::create_directory("temporal");
        write(4096,111);
        fs::rename("g.spv","temporal/temporal_g.spv");
        temporal();
        assert(work.misses==2 && captures==2);
        puts("Fresh process: warm hit, same-size template change, alias and temporal precedence verified");
        return 0;
    }
    for(int i=0;i<64;++i) {
        write(4096+i*4,static_cast<unsigned char>(i));
        run();
        for(int j=0;j<63;++j) run();
    }
    assert(captures==64 && imports==4096 && work.hits==4032 && work.misses==64);
    std::printf("ACO 4096 loads (64 cold + 4032 warm): %d successful template opens, %d extra full copies\n",opens,copies);
    if(opens!=4096 || copies) return 1;
    for(int n:{0,3,25,65537}) {
        write(n,0);
        try{run();assert(false);}catch(const std::runtime_error&){}
    }
    fs::resize_file("g.spv",64*1024*1024+4);
    try{run();assert(false);}catch(const std::runtime_error&){}
    assert(imports==4096 && captures==64);
    write(4096,0);
    puts("Invalid, unaligned and oversized templates rejected before Vulkan");
}
"""
aco_test = prefix + (io + driver + hot + route).replace('std::ifstream', 'Stream').replace(
    'std::memcpy(', 'counted(') + exercise
# Exercise the real native Check + WriteManifest. Synthetic folder and driver boundaries.
manifest = r"""
namespace nr { void logf(const char*,...) {} }
constexpr int VK_UUID_SIZE=16;
#define _stricmp strcasecmp
struct Module {uint64_t hash=0, bytes=0;};
struct Pipeline {Module module; int layout=0;};
std::string Describe(const Pipeline& p) {return std::to_string(p.layout);}
uint64_t Hash(const void* p,size_t n) {return pal::hash(p,n);}
std::map<std::wstring,std::vector<char>> disk;
int reads=0,scans=0,writes=0;
FILE* _wfopen(const wchar_t* path,const wchar_t*) {
    ++reads;auto at=disk.find(path);if(at==disk.end())return nullptr;
    FILE* f=std::tmpfile();assert(f);
    const auto& v=at->second;
    assert(std::fwrite(v.data(),1,v.size(),f)==v.size());
    return f;
}
#define _fseeki64 fseeko
#define _ftelli64 ftello
""" + extract(native,'struct File\n','void Walk(') + extract(native,'struct Manifest\n','std::string Write(') + r"""
Folder folder;
Folder Scan(const std::wstring&){++scans;return folder;}
void CacheUuid(int,uint8_t* id){std::memset(id,1,VK_UUID_SIZE);}
Manifest saved;
bool Read(const std::wstring&,Manifest& m,std::string&,bool& missing) {
    if(!writes){missing=true;return false;}m=saved;return true;
}
void CreateDirectoryW(const wchar_t*,void*){}
std::string Write(const Manifest& m){saved=m;++writes;return "manifest";}
bool WriteReplace(const std::wstring&,const char*,size_t){return true;}
bool SameUuid(const uint8_t* a,const uint8_t* b){return !std::memcmp(a,b,VK_UUID_SIZE);}
struct Capture {struct State {
    bool binaries=false,checked=false;
    std::string refused;
    int physical=0;
    std::vector<Pipeline> pipelines;
    std::unordered_set<std::string> described;
    Manifest manifest;
    std::wstring data;
    std::wstring Shaders()const{return {};}
    std::wstring ManifestPath()const{return {};}
    void WriteManifest();
};};
"""
read_start = 'template <class T> bool ReadAll(' if 'template <class T> bool ReadAll(' in native else 'bool ReadAll('
read_src = extract(native, read_start, '// Lemmylevni 2.1.12: native')
check = extract(native,'bool Check(', 'bool SameUuid(')
write = extract(native,'void Capture::State::WriteManifest()', 'struct ManifestPipelines::State')
verify = r"""
int main(){
    Capture::State s;
    for(int i=0;i<400;++i) {
        const auto name=std::to_string(1000+i);
        const std::wstring path(name.begin(),name.end());
        const unsigned n=(i<3 || i==100)?1024:2048;
        auto& bytes=disk[path];
        bytes.assign(n,i==2?1:static_cast<char>(i));
        folder.files.push_back({name+".spv",path,n});
        // 1000 has correct size but wrong hash. 1002 duplicates 1001. 1100 is distinct.
        if(i==1 || i==100) {
            s.pipelines.push_back({{Hash(bytes.data(),bytes.size()),n},i});
            s.described.insert(Describe(s.pipelines.back()));
        }
    }
    folder.hash=781;
    s.WriteManifest();
    assert(writes==1 && saved.entries.size()==2);
    assert(saved.entries[0].first=="1001.spv" && saved.entries[1].first=="1100.spv");
    int coldReads=reads;
    std::string why;
    std::map<std::string,std::vector<uint32_t>> code;
    assert(Check(saved,folder,why,&code) && code.size()==2);
    for(const auto& entry:saved.entries){
        const auto& words=code.at(entry.first);
        assert(words.size()==256 && Hash(words.data(),words.size()*4)==entry.second.module.hash);
    }
    s.manifest=saved;
    s.checked=true;
    scans=reads=0;
    for(int i=0;i<1000;++i)s.WriteManifest();
    assert(writes==1 && reads==0);
    std::printf("Native: cold manifest reads %d/400, validated unchanged rescans %d/1000, extra full copies %d\n",
                coldReads,scans,copies);
    if(coldReads!=4 || scans || copies) return 1;
    s.checked=false;
    // A new layout adds a new entry for the same shader. A same-size file change invalidates both.
    s.pipelines.push_back({s.pipelines[0].module,101});s.described.insert("101");
    s.WriteManifest();
    assert(writes==2 && saved.entries.size()==3 && Check(saved,folder,why,nullptr));
    auto broken=saved;
    broken.entries[2].second.module.hash++;
    assert(!Check(broken,folder,why,nullptr));
    disk[L"1001"][17]^=1;
    assert(!Check(saved,folder,why,nullptr));
    auto external=s;
    external.WriteManifest();
    assert(writes==3 && saved.entries[0].first=="1002.spv");
    assert(Check(saved,folder,why,nullptr));
    disk[L"1002"].resize(100);
    assert(!Check(saved,folder,why,nullptr));
    disk[L"1002"].resize(1024,1);
    assert(Check(saved,folder,why,nullptr));
    folder.hash++;
    assert(!Check(saved,folder,why,nullptr));
    puts("Native path, alias order, malformed duplicate, same-size stale shader and truncation verified");
}
"""
native_test = prefix + manifest + read_src + check.replace('std::memcpy(', 'counted(') + write + verify
flags = ['-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror']
if os.environ.get('SANITIZE') == '1':
    flags += ['-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
with tempfile.TemporaryDirectory() as temp:
    results = []
    for name, src in [('aco', aco_test), ('native', native_test)]:
        exe = Path(temp) / name
        subprocess.run(['g++', *flags, '-x', 'c++', '-', '-o', exe], input=src, text=True, check=True)
        results.append(subprocess.run([exe],cwd=temp,timeout=90).returncode)
        if name=="aco" and not results[-1]:
            results.append(subprocess.run([exe, "reopen"],cwd=temp,timeout=90).returncode)
    assert not any(results), results
