#include "dlssnr/LemmyLut.h"
#if __has_include("dlssnr/LemmyFilmLutData.h")
#include "dlssnr/LemmyFilmLutData.h"
#define HAVE_FILM_DATA 1
#endif
#include <fstream>
#include <iostream>
#include <stdexcept>

static void Check(bool value, const char* message) { if (!value) throw std::runtime_error(message); }
[[maybe_unused]] static bool Near(float a, float b, float tolerance=0.00002f) { return std::abs(a-b)<tolerance; }

int main(int argc, char** argv)
{
    try {
#ifndef HAVE_FILM_DATA
        (void)argc; (void)argv;
        Check(false,"Yeni renk dönüşümü gömülü üretim tablosunda bulunmuyor");
#else
        using namespace LemmyLut;
        Check(argc==2,"Gerçek dışa aktarılan cube yolu gerekli");
        std::ifstream file(argv[1]); Cube exported; std::string error;
        Check(file.good() && Parse(file,exported,error),"Dağıtılan gerçek cube ayrıştırılmalı");
        Cube embedded; embedded.size=FilmData::Size;
        embedded.rgb.assign(FilmData::Rgb.begin(),FilmData::Rgb.end());
        Check(embedded.size==33 && embedded.rgb.size()==35937,"Beklenen 33³ tablo eksik");
        Check(exported.size==embedded.size && exported.rgb==embedded.rgb,"Dışa aktarılan ve DLL'ye gömülen tablo aynı olmalı");
        float largestChange=0;
        for (unsigned b=0;b<embedded.size;++b) for(unsigned g=0;g<embedded.size;++g) for(unsigned r=0;r<embedded.size;++r) {
            const auto& v=embedded.rgb[b*embedded.size*embedded.size+g*embedded.size+r];
            const std::array<float,3> input{r/32.f,g/32.f,b/32.f};
            for(int c=0;c<3;++c) {
                Check(Finite(v[c]) && v[c]>=0 && v[c]<=1,"LUT değeri taşmış veya sonlu değil");
                largestChange=std::max(largestChange,std::abs(v[c]-input[c]));
            }
            const auto sampled=Sample(exported,input);
            for(int c=0;c<3;++c) Check(Near(sampled[c],v[c]),"RGB eksen/sıra eşleştirmesi bozuk");
        }
        Check(largestChange>0.025f,"Yeni LUT kimlik dönüşümü gibi davranıyor");
        const auto black=Sample(embedded,{0,0,0}),white=Sample(embedded,{1,1,1});
        for(int c=0;c<3;++c) Check(black[c]==0 && white[c]==1,"Siyah/beyaz uçları korunmalı");
        float previous=-1;
        for(unsigned i=0;i<=2048;++i) {
            const float x=i/2048.f;const auto v=Sample(embedded,{x,x,x});
            Check(Near(v[0],v[1]) && Near(v[1],v[2]),"Nötr griye renk baskısı eklenmiş");
            Check(v[0]>previous,"Gri rampasında ters ton veya düz kırpılma oluşmuş");previous=v[0];
        }
        // Hand-derived polynomial values at lattice vertices: T(.25)=.22375, T(.5)=.51, T(.75)=.79125.
        for(const auto& p:std::array<std::array<float,2>,3>{{{.25f,.22375f},{.5f,.51f},{.75f,.79125f}}}) {
            const auto v=Sample(embedded,{p[0],p[0],p[0]});
            for(float c:v)Check(Near(c,p[1]),"Ton eğrisinin beklenen davranışı değişmiş");
        }
        auto shared=std::make_shared<Cube>(embedded);Stack stack{true,{{shared,0,0,"@lemmylevni-film-v1",true}}};
        const std::array<float,3> source{.25f,.25f,.25f};
        Check(Apply(stack,source)==source,"Sıfır kuvvet bypass olmalı");
        stack.layers[0].strength=.5f;auto half=Apply(stack,source);
        for(float c:half)Check(Near(c,.236875f),"Yarı kuvvet gerçek LUT çıktısıyla harmanlanmalı");
        stack.layers[0].strength=.75f;auto initial=Apply(stack,source);
        for(float c:initial)Check(Near(c,.2303125f),"Menünün 0.75 başlangıç kuvveti doğru harmanlanmalı");
        stack.layers[0].strength=1;auto full=Apply(stack,source);
        for(float c:full)Check(Near(c,.22375f),"Tam kuvvet tabloyu uygulamalı");
        stack.layers[0].enabled=false;Check(Apply(stack,source)==source,"Katman kapalı bypass olmalı");
        stack.layers[0].enabled=true;stack.enabled=false;Check(Apply(stack,source)==source,"Genel kapalı bypass olmalı");
        stack.enabled=true;stack.layers[0].input=1;
        // Independent IEC sRGB numeric anchors: .25 code -> .050876088 linear, .22375 code -> .040993009 linear.
        const auto linear=Apply(stack,{.050876088f,.050876088f,.050876088f});
        for(float c:linear)Check(Near(c,.040993009f,0.00008f),"Doğrusal girdi sRGB tabloya yanlış dönüşmüş");
        const auto red=Sample(embedded,{1,0,0}),green=Sample(embedded,{0,1,0}),blue=Sample(embedded,{0,0,1});
        Check(red[0]>red[1] && red[0]>red[2] && green[1]>green[0] && green[1]>green[2] && blue[2]>blue[0] && blue[2]>blue[1],"Renk eksenleri karışmış");
        auto constant=std::make_shared<Cube>();constant->size=2;constant->rgb.assign(8,{.25f,.25f,.25f});
        Stack ordered{true,{{constant,1,0,"constant.cube",true},{shared,1,0,"@lemmylevni-film-v1",true}}};
        const auto constantThenFilm=Apply(ordered,{.7f,.2f,.1f});
        for(float c:constantThenFilm)Check(Near(c,.22375f),"Film son katmansa önceki kullanıcı LUT'unun çıktısını işlemeli");
        std::swap(ordered.layers[0],ordered.layers[1]);const auto filmThenConstant=Apply(ordered,{.7f,.2f,.1f});
        for(float c:filmThenConstant)Check(Near(c,.25f),"Son kullanıcı katmanı Film çıktısına uygulanmalı");
        Check(constantThenFilm!=filmThenConstant,"LUT sırasının değişmesi görünümü değiştirmeli");
        std::cout<<"Film LUT: gerçek 33³ tablo, üretim ayrıştırma/örnekleme, ton, nötr renk ve kuvvet davranışları geçti; en büyük kanal farkı="<<largestChange<<'\n';
#endif
        return 0;
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
