// Gerçek üretim denetleyicileri üzerinde sentetik zaman dizileri; GPU/oyun ölçümü değildir.
#include "../OptiScaler/framegen/xefg/XeFG_DynamicCount.h"
#include "../OptiScaler/framegen/xefg/XeFG_DynamicCap.h"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>

static int failed = 0;
static void Check(bool value, const char* name)
{
    std::cout << (value ? "BAŞARILI " : "BAŞARISIZ ") << name << '\n';
    failed += !value;
}

// RED kanıtı önceki kaynakta da aynı davranış dizisini çalıştırır. Eski
// denetleyici SDK sayısını kabul etmediği için bu ek alan onda bulunmaz.
template<class Sample> static Sample Queued(Sample s, double frames)
{
    if constexpr (requires { s.sdkQueuedFrames = frames; }) s.sdkQueuedFrames = frames;
    return s;
}

static void Hitches()
{
    XeFG_DynamicCount count;
    XeFG_DynamicCap cap;
    double now = 1000;
    auto feed = [&](double frame) {
        now += frame;
        count.Update(Queued(XeFG_DynamicCount::Sample{now,frame,0,120,0,0,5,1,1,1},2));
        cap.Update(Queued(XeFG_DynamicCap::Sample{now,frame,0,120,5,1},2));
    };
    feed(20);
    const auto beforeCount = count.PresentedFps(), beforeCap = cap.PresentedFps();
    feed(50); // Tam 2,5 kat filtrelenmez: eşik 'büyük' olmalı.
    Check(count.PresentedFps() < beforeCount && cap.PresentedFps() < beforeCap,
          "tam 2,5 katlık kare normal örnek olarak kabul edilir");
    count.Reset(); cap.Reset(); now=1000; feed(20);
    const auto stableCount = count.PresentedFps(), stableCap = cap.PresentedFps();
    feed(100);
    Check(count.PresentedFps() == stableCount && cap.PresentedFps() == stableCap,
          "ilk tekil uzun kare ortalamayı değiştirmez");
    feed(100);
    Check(count.PresentedFps() == stableCount && cap.PresentedFps() == stableCap,
          "ikinci uzun kare ortalamayı değiştirmez");
    feed(100);
    Check(count.PresentedFps() < stableCount && cap.PresentedFps() < stableCap,
          "üçüncü ardışık uzun kare yük değişimi olarak kabul edilir");
    const auto thirdCount = count.PresentedFps(), thirdCap = cap.PresentedFps();
    feed(120);
    Check(count.PresentedFps() < thirdCount && cap.PresentedFps() < thirdCap,
          "süren yükün dördüncü karesi tekrar tekil sanılıp atılmaz");
}

static void PersistentSlowLoad()
{
    XeFG_DynamicCount count;
    XeFG_DynamicCap cap;
    int a=1,b=1; double now=1000;
    count.Update(Queued(XeFG_DynamicCount::Sample{now,20,0,30,0,0,5,a,1,1},a+1));
    cap.Update(Queued(XeFG_DynamicCap::Sample{now,20,0,30,5,b},b+1));
    for (int i=0;i<120;++i) {
        now += 500;
        a=count.Update(Queued(XeFG_DynamicCount::Sample{now,500,0,30,0,0,5,a,1,1},a+1));
        b=cap.Update(Queued(XeFG_DynamicCap::Sample{now,500,0,30,5,b},b+1));
    }
    Check(count.PresentedFps() < 20 && cap.PresentedFps() < 20,
          "250 ms üstündeki sürekli yük ölçüme girer");
    std::cout << "SÜREN YÜK count=" << a << " cap=" << b << '\n';
    Check(a>1 && b>1, "500 ms sürekli karelerde denetleyici karar verebilir");
}

static void Backoff()
{
    XeFG_DynamicCount count;
    XeFG_DynamicCap cap;
    int a=2,b=2; double now=0, maxA=0,maxB=0;
    unsigned lateA=0,lateB=0,undosA=0,undosB=0;
    // Gerçek iş 5 ms; GPU kuyruğu toplam süreyi 30 ms altında bırakmıyor.
    // 3x 100 FPS tutar, 2x 66,7 FPS'e düşer. Bekleme aşağı adımı fazla iyimser gösterir.
    while(now<1400000) {
        now += 30;
        const int nextA=count.Update(Queued(XeFG_DynamicCount::Sample{now,30,25,100,100,100,2,a,1,1},a+1));
        const int nextB=cap.Update(Queued(XeFG_DynamicCap::Sample{now,30,25,100,2,b},b+1));
        if(nextA!=a && count.LastReason()==XeFG_DynamicCount::Reason::Undo) {++undosA;if(now>800000)++lateA;}
        if(nextB!=b && cap.LastReason()==XeFG_DynamicCap::Reason::Undo) {++undosB;if(now>800000)++lateB;}
        a=nextA;b=nextB;maxA=std::max(maxA,count.BackoffMs());maxB=std::max(maxB,cap.BackoffMs());
    }
    std::cout<<"BEKLEME count="<<maxA<<" cap="<<maxB<<" tekrar="<<undosA<<','<<undosB<<" son600="<<lateA<<','<<lateB<<'\n';
    Check(maxA==600000 && maxB==600000, "başarısız aşağı adım beklemesi 600 saniyeye ulaşır ve aşmaz");
    Check(lateA<=2 && lateB<=2, "yerleşmiş ağır yükte son 600 saniyede başarısız deneme sınırlıdır");
    Check(a==2 && b==2, "başarısız aşağı adım önceki çalışan çarpana döner");
}

int main()
{
    Hitches(); PersistentSlowLoad(); Backoff();
    return failed ? 1 : 0;
}
