// The runtime's literal scanner: comments are not recognized by fscanf.
#include <cstdio>
#include <map>
#include <stdexcept>
#include <string>
static std::map<std::string,std::string> read(const char* path) {
    FILE* file=std::fopen(path,"r");
    if(!file) throw std::runtime_error("alias file missing");
    std::map<std::string,std::string> aliases;
    char a[128],b[128];
    while(std::fscanf(file,"%127s %127s",a,b)==2) aliases[a]=b;
    std::fclose(file);
    return aliases;
}
int main(int argc,char** argv) try {
    if(argc!=3)return 2;
    const auto actual=read(argv[1]),required=read(argv[2]);
    for(const auto& pair:required) {
        auto found=actual.find(pair.first);
        if(found==actual.end()||found->second!=pair.second)return 3;
    }
    auto custom=actual.find("custom.spv");
    if(custom==actual.end()||custom->second!="custom_native.spv")return 4;
    return 0;
} catch(...) {return 5;}
