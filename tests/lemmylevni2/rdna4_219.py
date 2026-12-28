"""Run production INI mapping, ImGui controls and builder preflight, optionally with local base models."""
from pathlib import Path
import os, subprocess, tempfile, sys
root = Path(__file__).resolve().parents[2]
nr = root / 'OptiScaler/dlssnr'
runtime = nr / 'backend/mochizuki_runtime'
def cut(path, start, end):
    s = path.read_text(encoding='utf8')
    i = s.index(start)
    return s[i:s.index(end, i)]
menu = cut(nr/'DlssNr_Menu.cpp', 'static void MochizukiNetworkControls(', '    static const char* const profiles[] =')
assert 'Optimized layers' not in menu
host = runtime / 'MochizukiNrRuntime.cpp'
assert 'key.layers = 0;' in host.read_text()
backend = cut(nr/'backend/MochizukiBackend.cpp','    const bool int4 = cfg.', '    // Cascade detail,')
layers = cut(root/'OptiScaler/Config.cpp','            const auto layersWord =', '            MochizukiSmallOptimizedLayers.')
settings = (root/'OptiScaler/Config.cpp').read_text()
for key in ('MochizukiInt4','MochizukiOptimizedLayers','MochizukiSmallOptimizedLayers','MochizukiExperimental'):
    assert key+'.set_from_config' in settings and 'ini.SetValue("DlssNr", "'+key+'"' in settings
assets = (root/'tools/rdna4_219.tsv').read_text().splitlines()
assert len(assets) == 232
expected = ''.join('    { "' + name.removeprefix('dlssnr-amd/') + '", "'+sha+'" },\n'
                   for sha,name in (row.split('\t') for row in assets))
assert (runtime/'Rdna4Files.inc').read_text() == expected
src = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <optional>
#include <string>
#include <unordered_set>
#include <vector>
#include <openssl/sha.h>
// Windows rpcndr.h can expose this macro via d3d12.h.
#define small char
namespace fs=std::filesystem;
namespace nr { int logs; void logf(const char*,...){ ++logs; } }
std::string Hex(unsigned char* hash) {
    char out[65]{};
    for(int i=0;i<32;i++) std::snprintf(out+2*i,3,"%02x",hash[i]);
    return out;
}
std::vector<uint8_t> ReadWhole(const fs::path& p){
    std::ifstream in(p,std::ios::binary);
    if (!in) return {};
    std::vector<uint8_t> b(fs::file_size(p));
    in.read((char*)b.data(),b.size());return b;
}
std::string Sha256Hex(const std::vector<uint8_t>& b) {
    unsigned char h[32]; SHA256(b.data(),b.size(),h);return Hex(h);
}
bool damageWrite=false;
std::string WeightFileHash(const fs::path& p) {
    if(damageWrite && p.extension()==".tmp"){
        damageWrite=false;
        fs::resize_file(p,fs::file_size(p)-1);
    }
    return Sha256Hex(ReadWhole(p));
}
FILE* _wfopen(const char* p,const wchar_t*) {return std::fopen(p,"wb");}
unsigned arch, writes, item, target=9;
struct Flag { bool b=false; bool value_or_default()const{return b;}
              void operator=(bool v){++writes;b=v;} };
struct Config {Flag MochizukiInt4,MochizukiExperimental,MochizukiOriginalModel,MochizukiAco;};
namespace Util { fs::path DllPath(){return "OptiScaler.dll";} }
int MochizukiNetwork(std::string&,const char*&){return arch;}
constexpr int ImGuiSelectableFlags_Disabled=1,ImGuiSelectableFlags_None=0,ImGuiHoveredFlags_AllowWhenDisabled=2;
void HelpMarker(const char*){}
namespace ImGui {
bool BeginCombo(const char*,const char*){item=0;return true;}
bool Selectable(const char*,bool,int disabled){return item++==target && !disabled;}
bool IsItemHovered(int){return false;}
void SetTooltip(const char*,const char*){}
void EndCombo(){}
}
''' + menu + '}\n' + cut(host,'static bool MakeWeights(', '// Verify on the builder thread only.') + cut(
    host,'static int PrepareRdna4(', '// What a network is built for:') + r'''
int main(int argc,char**argv){
''' + layers + r'''
    for (const char* value: {"quality","balanced","performance","ultra","ultraperformance","ultra performance","0","1","2","3"}) {
        assert(layersWord(value).has_value());
        for (unsigned mask=0;mask<32;mask++){
            Config cfg{{bool(mask&1)},{bool(mask&2)},{bool(mask&4)},{bool(mask&8)}};
            arch=(mask&16)?1:0;
            writes=0;MochizukiNetworkControls(&cfg);assert(!writes && item==4);
''' + backend + r'''
            int request=int4?3:experimental?2:original?0:1;
            assert(request==((mask&1)?3:(mask&4)?0:(mask&2)?2:1));
            nr::logs=0;
            int got=PrepareRdna4("missing",request,!arch,cfg.MochizukiAco.b);
            assert(got==((mask&5)?0:1) && nr::logs==int(request>=2));
        }
    }
    puts("PASS 320 INI / UI cases, no edits, missing files, ACO off, FP16 fallback");
    if (argc!=2) return 0;
    const fs::path root=argv[1];
    for(int n:{2,3}){
        auto test=[&](bool enabled,int want){
            nr::logs=0;
            int got=PrepareRdna4(root,n,true,enabled);
            assert(got==want && nr::logs<=1);
        };
        int base=3-n;
        test(false,base);
        assert(PrepareRdna4(root,n,false,true)==base);
        auto file=root/"aco-cache"/(n==2?"r4-small.nrb":"r4-silver.nrb");
        damageWrite=true;
        test(true,base);
        assert(!damageWrite && !fs::exists(file) && !fs::exists(file.string()+".tmp"));
        test(true,n);test(true,n);
        auto damage=[&](const fs::path& p){
            std::fstream f(p,std::ios::in|std::ios::out|std::ios::binary);
            char c; f.get(c);assert(f);f.seekp(0);f.put(c^1);f.flush();assert(f);
            test(true,base);
            f.seekp(0);f.put(c);f.flush();assert(f);
        };
        damage(file);
        auto path=root/"aco"/(n==2?"r4-small":"r4-silver");
        damage(path/"shaders"/"block-routes.txt");
        damage(path/(n==2?"CC_SMALL_FP8_OPTIMIZED.bin.sha256":"CC_SILVER_AARDWOLD_OPTIMIZED.bin.sha256"));
        auto record=fs::directory_iterator(root/"aco/r4/records")->path();
        damage(record);
        auto kernel=path/"shaders/g_fswin32p.spv";
        fs::rename(kernel,kernel.string()+".missing");test(true,base);
        fs::rename(kernel.string()+".missing",kernel);test(true,n);
        printf("PASS %s generated/cached, corrupted weights, record, routes, hash, missing shader\n",WeightFileHash(file).c_str());
    }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    (p/'test.cpp').write_text(src)
    subprocess.run(['g++','-std=c++20','-O2','-I',str(runtime),'test.cpp','-o','test','-lcrypto'],cwd=p,check=True)
    args=[]
    if len(sys.argv)==3:
        # Only writable disposable copies, never touch the installed pack or the release models.
        import shutil
        data=p/'dlssnr-amd'
        for row in assets:
            name=row.split('\t')[1]
            (p/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(Path(sys.argv[1])/name,p/name)
        for name in ('dlssnr.bin','dlssnr-small.bin'):
            (data/name).symlink_to(Path(sys.argv[2]).resolve()/name)
        args=[str(data)]
    else:
        assert len(sys.argv)==1
    subprocess.run(['./test',*args],cwd=p,check=True)
