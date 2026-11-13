#if __has_include("telemetry/GpuTimingDisplay.h")
#include "telemetry/GpuTimingDisplay.h"
#define HAVE_DISPLAY 1
#endif
#include <iostream>
#include <stdexcept>
static void Check(bool value,const char* message){if(!value)throw std::runtime_error(message);}
int main(){try{
#ifndef HAVE_DISPLAY
    Check(false,"NR metni farklı GPU örneklerini 250 ms aralıkla göstermeli");
#else
    using namespace Lemmylevni::Telemetry;
    Snapshot s;s.enabled=true;s.context=11;s.sourceEpoch=8;s.neuralMs={true,8};s.neuralSampleAt=100;
    s.model.generation=7;s.model.kind=1;s.model.flags=MOCHIZUKI_NR_MODEL_RESOLVED;
    const auto raw=s;
    GpuTimingDisplay display;
    Check(display.Update(s,100,true,s.model).value==8,"İlk geçerli örnek görünmeli");
    for(int n=1;n<200;++n)display.Update(s,100+n*.5,true,s.model);
    Check(display.SamplesObserved()==1,"Aynı örnek menü çizimi başına yeniden sayılmamalı");
    s.neuralSampleAt=200;s.neuralMs.value=12;
    Check(display.Update(s,200,true,s.model).value==8,"250 ms dolmadan metin korunmalı");
    s.neuralSampleAt=300;s.neuralMs.value=20;
    Check(display.Update(s,350,true,s.model).value==16,"Yeni örnekler bir kez ortalanmalı");
    Check(display.SamplesObserved()==3,"Benzersiz örnek sayısı");
    Check(!display.Update(s,2301,true,s.model).known,"Eskimiş sayı hemen silinmeli");
    s.neuralSampleAt=2400;s.neuralMs.value=25;
    Check(display.Update(s,2400,true,s.model).value==25,"Taze ölçüm eski ortalamadan bağımsız olmalı");
    auto other=s.model;++other.generation;
    Check(!display.Update(s,2401,true,other).known,"Yeni model eski modele ait sayıyı göstermemeli");
    s.model=other;s.neuralSampleAt=2410;
    Check(display.Update(s,2410,true,other).known,"Yeni modelin kendi örneği kabul edilmeli");
    ++s.sourceEpoch;s.neuralMs={};
    Check(!display.Update(s,2411,true,other).known,"Kaynak dönemi değişiminde metin hemen silinmeli");
    s.neuralSampleAt=2420;s.neuralMs={true,30};
    Check(display.Update(s,2420,true,other).value==30,"Yeni kaynak dönemi");
    Check(!display.Update(s,2421,false,other).known,"NR kapatılınca sayı silinmeli");
    Check(!display.Update(s,2000,true,other).known,"Gelecek zamanlı örnek reddi");
    s.enabled=false;Check(!display.Update(s,2500,true,other).known,"Telemetri kapalıysa ölçüm uydurulmamalı");
    Check(raw.neuralMs.value==8&&raw.neuralSampleAt==100,"Ham kayıtlar değişmemeli");
#endif
    std::cout<<"NR gösterim davranışları geçti\n";return 0;
}catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}}
