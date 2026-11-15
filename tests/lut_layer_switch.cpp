#include "dlssnr/LemmyLut.h"
#include <iostream>
#include <stdexcept>
#include <limits>

static void Check(bool value, const char* what) { if (!value) throw std::runtime_error(what); }

template<class Layer> void Run()
{
    if constexpr (!requires(Layer layer) { layer.enabled; }) {
        Check(false, "Kapalı katman kuvvetini kaybetmeden atlanabilmeli");
    } else {
        auto cube = std::make_shared<LemmyLut::Cube>();
        cube->size = 2;
        cube->rgb.assign(8, {1.f, 0.f, 0.f});
        Layer layer {cube, .5f, 0, "Doğal [gece].cube"};
        LemmyLut::Stack stack {true, {layer}};
        const std::array<float,3> input {.2f, .4f, .6f};
        auto out = LemmyLut::Apply(stack, input);
        Check(std::abs(out[0]-.6f)<.00001f && std::abs(out[1]-.2f)<.00001f, "Eski katman varsayılan açık kalmalı");
        auto& stored = static_cast<Layer&>(stack.layers[0]);
        stored.enabled = false;
        Check(LemmyLut::Apply(stack, input)==input, "Kapalı katman uygulanmamalı");
        Check(stored.strength==.5f && stored.file=="Doğal [gece].cube" && stored.input==0, "Katman ayarı korunmalı");
        stored.enabled = true;
        Check(LemmyLut::Apply(stack, input)==out, "Yeniden açılan katman aynı görünümü vermeli");
        stack.enabled = false;
        Check(LemmyLut::Apply(stack,input)==input && stored.enabled, "Genel anahtar katman durumunu değiştirmemeli");
        stack.enabled = true;
        stack.layers.push_back(layer);
        static_cast<Layer&>(stack.layers[0]).enabled = false;
        Check(LemmyLut::Apply(stack,input)==out, "Katman sırası ve bağımsız atlama korunmalı");
        stack.layers[1].strength=std::numeric_limits<float>::infinity();
        Check(LemmyLut::Apply(stack,input)==input,"Sonsuz kuvvet GPU/CPU katmanına alınmamalı");
    }
}
int main() { try { Run<LemmyLut::Layer>(); std::cout<<"LUT katman davranışları geçti\n"; return 0; }
    catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; } }
