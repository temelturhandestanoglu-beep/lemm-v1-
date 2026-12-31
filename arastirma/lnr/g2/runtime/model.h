#pragma once
#include <vector>
#include <cstdint>
#include <cmath>
#include <stdexcept>
#include <fstream>
#include <algorithm>
namespace g2 {
struct Model {
    unsigned w=0,id=0,version=0;
    std::vector<float> p;
    explicit Model(const char* name) {
        std::ifstream f(name,std::ios::binary);
        uint32_t h[5];
        if (!f.read((char*)h,20)) throw std::runtime_error("missing or short model");
        w=h[2]; id=h[4];version=h[1];
        bool spatial=version==2 && (w==8||w==16||w==32) && h[3]==9*w*w+32*w+3;
        bool fast=version==3 && w==8 && h[3]==41;
        if(h[0]!=0x32474e4c || !(spatial||fast))
            throw std::runtime_error("expected LNG2 v2 or v3");
        p.resize(h[3]);
        auto b=reinterpret_cast<unsigned char*>(p.data());
        if(!f.read((char*)b,p.size()*4) || f.peek()!=EOF) throw std::runtime_error("model length");
        uint32_t check=2166136261u;
        for(size_t i=0;i<4*p.size();++i) check=(check^b[i])*16777619u;
        if(check!=id) throw std::runtime_error("model checksum");
        for(float v:p) if(!std::isfinite(v) || std::abs(v)>8) throw std::runtime_error("weights");
    }
};
}
