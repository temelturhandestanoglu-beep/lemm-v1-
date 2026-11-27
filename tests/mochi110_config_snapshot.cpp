// Actual core INI readers. Only the native owner's accepted document callback is
// modeled; concurrent disk edits must not enter an already admitted epoch.
#include <atomic>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <vector>
#if __has_include("nr_config_input.hpp")
#include "nr_config_input.hpp"
#define HAS_CONFIG_INPUT110 1
#else
#define HAS_CONFIG_INPUT110 0
// Before the seam exists, the real production readers ignore this observer.
// The RED cases therefore execute the old reader and observe the wrong file.
namespace nr::config_input {
enum class Result { unhandled, unavailable, ready };
using Reader=Result(*)(const std::string&,std::string&);
inline std::atomic<Reader> reader{nullptr};
}
#endif
#include "nr_ini_network.hpp"
#include "nr_ini_int4.hpp"
#include "nr_path_win.hpp"

namespace fs=std::filesystem;
static std::string ownedPath,accepted;
static bool available=true;
static std::mutex acceptedMutex;
static std::atomic<unsigned> observations{0};
static const std::string before="[Network]\nModel=CC_SMALL_FP8\nHistory Precision=16\nMotion Without Depth=0\n[CC_SILVER_AARDWOLD_OPTIMIZED]\nLayers=quality\n";
static const std::string after="[Network]\nModel=CC_SILVER_AARDWOLD\nHistory Precision=32\nMotion Without Depth=1\n[CC_SILVER_AARDWOLD_OPTIMIZED]\nLayers=ultra performance\n";
static void require(bool b,const char* why){if(!b)throw std::runtime_error(why);}
static void write(const fs::path& path,const std::string& text){std::ofstream f(path,std::ios::binary);f<<text;require(bool(f),"fixture write");}
static nr::config_input::Result owner(const std::string& path,std::string& text){
    ++observations;
    if(path!=ownedPath)return nr::config_input::Result::unhandled;
    std::lock_guard lock(acceptedMutex);
    if(!available)return nr::config_input::Result::unavailable;
    text=accepted;return nr::config_input::Result::ready;
}
static void values(const std::string& path,bool old){
    require(nr::ini_network(path)==(old?1:0),"network must come from the accepted document");
    require(nr::ini_network_key(path,"history precision")== (old?"16":"32"),"history precision must use the same accepted source");
    require(nr::ini_network_key(path,"motion without depth")== (old?"0":"1"),"motion policy must use the accepted source");
    require(nr::ini_layers(path,"cc_silver_aardwold_optimized")== (old?0:3),"optimized level must use the accepted source");
}
static std::string utf16(const std::string& text){
    std::string result="\xFF\xFE";
    for(unsigned char c:text){result+=char(c);result+='\0';}return result;
}
static void profile(const std::string& path,const std::string& expected){
    char output[80]{};
    const auto size=nr::u8::profile("NETWORK","Model","fallback",output,sizeof output,path);
    require(output==expected&&size==expected.size(),"Windows profile reader escaped its accepted document");
    char shortOutput[5]{};
    require(nr::u8::profile("NETWORK","Model","fallback",shortOutput,sizeof shortOutput,path)==4&&
        shortOutput==expected.substr(0,4),"profile bounded output behavior changed");
    require(nr::u8::profile("NETWORK","Model","fallback",nullptr,0,path)==0,"profile zero-size output changed");
}
int main(int argc,char** argv){
    try{
        require(argc==3,"case and scratch path required");const std::string which=argv[1];
        const auto dir=fs::path(argv[2]);fs::create_directories(dir);ownedPath=(dir/"owned.ini").string();
        accepted=before;write(ownedPath,after);
        if(which=="file"){
            values(ownedPath,false);const auto other=(dir/"other.ini").string();write(other,before);
            nr::config_input::reader.store(owner);values(other,true);
        }else if(which=="snapshot"){
            nr::config_input::reader.store(owner);values(ownedPath,NR_EMBEDDED_OWNER!=0);
            write(ownedPath,"[Network]\nModel=CC_SMALL_FP8_OPTIMIZED\n");
            require(nr::ini_network(ownedPath)==(NR_EMBEDDED_OWNER?1:2),"external edit bypassed the accepted epoch");
        }else if(which=="unavailable"){
            available=false;nr::config_input::reader.store(owner);
            if(NR_EMBEDDED_OWNER){
                require(nr::ini_network(ownedPath)==-1,"unavailable snapshot fell back to live model file");
                require(nr::ini_network_key(ownedPath,"history precision").empty(),"unavailable snapshot leaked live history setting");
                require(nr::ini_layers(ownedPath,"cc_silver_aardwold_optimized")==-1,"unavailable snapshot leaked live layer setting");
            }else values(ownedPath,false);
        }else if(which=="concurrent"){
            nr::config_input::reader.store(owner);std::atomic<bool> start{false},failed{false};
            std::vector<std::thread> readers;
            for(unsigned i=0;i<4;++i)readers.emplace_back([&]{while(!start.load())std::this_thread::yield();
                try{for(unsigned j=0;j<250;++j)values(ownedPath,true);}catch(...){failed=true;}});
            start=true;for(unsigned i=0;i<100;++i)write(ownedPath,i%2?after:"[Network]\nModel=CC_SMALL_FP8_OPTIMIZED\n");
            for(auto& t:readers)t.join();require(!failed,"concurrent disk writes escaped accepted snapshot");
        }else if(which.rfind("profile",0)==0){
            nr::config_input::reader.store(owner);
            if(which=="profile-unavailable")available=false;
            else if(which=="profile-empty")accepted.clear();
            else if(which=="profile-utf16"){
                accepted=utf16(before);write(ownedPath,utf16(after));
            }else if(which=="profile-utf8"){
                accepted="\xEF\xBB\xBF"+before;write(ownedPath,"\xEF\xBB\xBF"+after);
            }
            profile(ownedPath,NR_EMBEDDED_OWNER?
                (available&&!accepted.empty()?"CC_SMALL_FP8":"fallback"):"CC_SILVER_AARDWOLD");
            const auto other=(dir/"other-profile.ini").string();
            write(other,"; comment\n[ Network ]\n Model = 'CC_SMALL_FP8' \n[Else]\nModel=ignored\n[Network]\nModel=ignored\n");
            profile(other,"CC_SMALL_FP8");
        }else if(which=="bom"){
#if HAS_CONFIG_INPUT110
            accepted="\xEF\xBB\xBF"+before;nr::config_input::reader.store(owner);
            values(ownedPath,true);
            std::string raw;require(nr::config_input::read(ownedPath,raw)&&raw==accepted,"whole-document reader altered accepted bytes");
            accepted="\xEF\xBB\xBF[Layer1]\nNetwork=CC_SMALL_FP8\n";
            nr::config_input::Input input(ownedPath);char chunk[32];
            require(input.gets(chunk,sizeof chunk)&&std::string(chunk)=="[Layer1]\n","first layer section lost to UTF-8 BOM");
            accepted="\xEF\xBB\xBF";
            nr::config_input::Input empty(ownedPath);require(!empty.gets(chunk,sizeof chunk),"BOM-only document must have no parsed lines");
#else
            require(false,"snapshot BOM seam absent");
#endif
        }else if(which=="chunks"||which=="lifetime"){
#if HAS_CONFIG_INPUT110
            nr::config_input::reader.store(owner);
            if(which=="lifetime"){
                nr::config_input::Input held(ownedPath);require(bool(held),"snapshot input missing");
                {std::lock_guard lock(acceptedMutex);accepted=after;available=false;}
                std::string text;char chunk[7];while(held.gets(chunk,sizeof chunk))text+=chunk;
                require(text==before,"admitted reader did not keep its owned snapshot");
            }else{
                const std::string text="ab\n123456789\nlast";
                write(ownedPath,text);accepted=text;
                nr::config_input::Input input(ownedPath);require(bool(input),"input missing");
                std::vector<std::string> pieces;char chunk[5];while(input.gets(chunk,sizeof chunk))pieces.emplace_back(chunk);
                require(pieces==std::vector<std::string>{"ab\n","1234","5678","9\n","last"},"fgets chunk/EOF semantics changed");
                std::string whole;require(nr::config_input::read(ownedPath,whole)&&whole==text,"whole-document reader differs");
            }
#else
            require(false,"snapshot input lifetime/chunk seam absent");
#endif
        }else require(false,"unknown case");
        require(NR_EMBEDDED_OWNER||observations.load()==0,"standalone reader invoked embedded callback");
        std::cout<<"PASS "<<which<<" embedded="<<NR_EMBEDDED_OWNER<<'\n';return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
