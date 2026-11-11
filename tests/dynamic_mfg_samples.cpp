// Zorunlu kontrol verisinin ömrü; işletim sistemi, SDK ve GPU çalıştırılmaz.
#include "../OptiScaler/framegen/xefg/XeFG_DynamicSamples.h"
#include <iostream>
#include <limits>
#include <thread>
#include <atomic>

static int failed=0;
static void Check(bool value,const char* label)
{
    std::cout<<(value?"BAŞARILI ":"BAŞARISIZ ")<<label<<'\n'; failed+=!value;
}
struct Source
{
    xefg::DynamicSamples samples;
    std::uintptr_t context=1;
    int accepted=5;
    bool generation=true;
    double now=1000;
    xefg::DynamicGeometry geometry{1,1,1920,1920,1080,1080,0,0,0,0,2560,1440,false};
    Source() { samples.SetCollecting(true); samples.SetGeometry(geometry); }
    xefg::PresentTicket Ticket() { return samples.Capture(context,accepted,generation); }
    xefg::DynamicInput Feed(unsigned queued=6,bool presentOk=true,bool queryOk=true,bool generationOk=true)
    {
        now+=20;auto ticket=Ticket();
        samples.Publish(ticket,now,presentOk,queryOk,queued,generation,generationOk);
        return samples.Take(now);
    }
    void Warm() { for(unsigned i=0;i<xefg::DynamicSamples::CountTransitionPresents;++i) Feed(); }
};

int main()
{
    {
        Source s;s.Warm();auto a=s.Feed();
        Check(a.fresh&&a.sdkQueuedFrames==6,"başarılı SDK örneği alınır");
        Check(!s.samples.Take(s.now).fresh,"aynı SDK örneği iki kez sayılmaz");
        auto failedQuery=s.Feed(0,true,false);
        Check(!failedQuery.fresh&&failedQuery.resetTiming,"başarısız SDK sorgusu bilinmeyendir");
        auto zero=s.Feed(0);
        Check(zero.fresh&&zero.sdkQueuedFrames==0,"başarılı sıfır kare örneği sıfır olarak korunur");
        Check(!s.Feed(6,false).fresh,"başarısız Present geçerli ölçüm sayılmaz");
        Check(!s.Feed(6,true,true,false).fresh,"kare üretimi hatası başarı sayılmaz");
        Check(!s.Feed(7).fresh,"kapasiteyi aşan SDK sayısı ölçüme girmez");
    }
    {
        Source s;s.Warm();s.Feed();auto ticket=s.Ticket();
        s.samples.Reset();s.samples.SetCollecting(true);s.samples.SetGeometry(s.geometry);s.Ticket();
        Check(!s.samples.Publish(ticket,s.now,true,true,6,true,true),"aynı adres yeniden kullanılsa da eski bağlam bileti reddedilir");
    }
    {
        Source s;s.Warm();auto ticket=s.Ticket();
        s.geometry.depthWidth=1280;s.geometry.depthHeight=720;s.samples.SetGeometry(s.geometry);
        Check(!s.samples.Publish(ticket,s.now,true,true,6,true,true),"çözünürlükten kalmış örnek reddedilir");
        Check(s.samples.Take(s.now).resetAll,"geometri değişimi denetleyici geçmişini sıfırlar");
        ticket=s.Ticket();s.geometry.fullscreen=true;s.samples.SetGeometry(s.geometry);
        Check(!s.samples.Publish(ticket,s.now,true,true,6,true,true),"pencere modu değişiminin eski örneği reddedilir");
        ticket=s.Ticket();s.geometry.motionLeft=20;s.samples.SetGeometry(s.geometry);
        Check(!s.samples.Publish(ticket,s.now,true,true,6,true,true),"hareket viewport değişiminin eski örneği reddedilir");
    }
    {
        Source s;s.Warm();s.Feed();auto old=s.Ticket();s.accepted=2;s.Ticket();
        Check(!s.samples.Publish(old,s.now,true,true,6,true,true),"çarpan değişimi eski bileti geçersizleştirir");
        bool firstThreeUnknown=true;
        for(unsigned i=0;i<3;++i) firstThreeUnknown&=!s.Feed(3).fresh;
        Check(firstThreeUnknown,"çarpan değişiminden sonraki üç kuyruk partisi karar için kullanılmaz");
        const auto a=s.Feed(3);
        Check(a.fresh&&a.sdkQueuedFrames==3,"yeni çarpan döneminin taze örneği alınır");
    }
    {
        Source s;s.Warm();s.Feed();auto old=s.Ticket();
        Check(s.samples.SetFocus(0),"arka plan geçişi kararı durdurur");
        Check(!s.samples.Publish(old,s.now,true,true,6,true,true),"odak değişiminden önceki bilet reddedilir");
        Check(!s.Feed().fresh&&s.samples.SetFocus(-1),"belirsiz odak arka plan durumunu kaldırmaz");
        Check(!s.samples.SetFocus(1),"kesin öne dönüş kararı yeniden açar");
        const auto reset=s.samples.Take(s.now);
        Check(reset.resetAll&&!reset.fresh,"öne dönüş eski ortalamaları sıfırlar");
        s.Warm();Check(s.Feed().fresh,"öne dönüşten sonra taze örneklerle yeniden başlar");
    }
    {
        Source s;s.Warm();s.Feed();auto ticket=s.Ticket();
        Check(s.samples.Publish(ticket,s.now,true,true,6,true,true),"yeni bilet tamamlanır");
        Check(!s.samples.Publish(ticket,s.now,true,true,0,true,true),"aynı bileti tekrar tamamlamak sonucu değiştirmez");
        const auto stale=s.samples.Take(s.now+xefg::DynamicSamples::MaximumAgeMs+1);
        Check(!stale.fresh&&stale.resetTiming,"eskimiş örnek geçerli sayı gibi kullanılmaz");
        ticket=s.Ticket();s.samples.Publish(ticket,std::numeric_limits<double>::quiet_NaN(),true,true,6,true,true);
        Check(!s.samples.Take(s.now).fresh,"NaN zamanı hızlı matematik derlemesinde de reddedilir");
    }
    {
        Source s;s.Warm();s.samples.SetCollecting(false);auto ticket=s.Ticket();
        Check(s.samples.Publish(ticket,s.now,true,true,6,true,true),"dinamik kapalıyken mevcut sunum bileti geçerli kalır");
        Check(!s.samples.Take(s.now).fresh,"dinamik kapalıyken ek kontrol örneği toplanmaz");
        s.samples.SetCollecting(true);s.Warm();Check(s.Feed().fresh,"yeniden açma önceki dönemi kullanmaz");
    }
    {
        // A cancellation can race an already captured completion. Every ticket
        // captured before Reset must be rejected even after address reuse.
        Source s;s.Warm();std::atomic<bool> reset{false};auto ticket=s.Ticket();bool accepted=false;
        std::thread publisher([&]{while(!reset.load(std::memory_order_acquire))std::this_thread::yield();
            accepted=s.samples.Publish(ticket,1200,true,true,6,true,true);});
        s.samples.Reset();s.samples.Capture(1,5,true);reset.store(true,std::memory_order_release);publisher.join();
        Check(!accepted,"eşzamanlı kapanıştan sonra eski tamamlanma reddedilir");
    }
    return failed?1:0;
}
