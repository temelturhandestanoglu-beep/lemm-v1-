#include "../OptiScaler/telemetry/GpuTimingPlan.h"
#include <iostream>
#include <stdexcept>

namespace T = Lemmylevni::Telemetry;
static unsigned checks=0;
static void Require(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
int main()
{
    try
    {
        std::array<T::StageRange,2> ranges{};
        const std::uintptr_t both[]{101,202}, reversed[]{202,101}, one[]{101}, unrelated[]{303};
        ranges[0]={101,202}; ranges[1]={101,101};
        auto result=T::ValidateSubmission(ranges,both,2);
        Require(result.safe && result.samples==3, "Üretici/tüketici aralığı ve akış ölçümü reddedildi");
        Require(!T::ValidateSubmission(ranges,reversed,2).safe, "Ters sunum sırası kabul edildi");
        Require(!T::ValidateSubmission(ranges,one,1).safe, "Sunulmayan tüketici başarı sayıldı");
        Require(!T::ValidateSubmission(ranges,unrelated,1).safe, "İlgisiz sunum ölçümün fence'i sayıldı");
        Require(!T::ValidateSubmission(ranges,nullptr,0).safe, "Boş sunum kabul edildi");
        const std::uintptr_t duplicates[]{101,202,101};
        Require(!T::ValidateSubmission(ranges,duplicates,3).safe, "Belirsiz yinelenen komut listesi kabul edildi");
        ranges[0]={101,0};
        result=T::ValidateSubmission(ranges,one,1);
        Require(result.safe && result.samples==2, "Başlangıcı sunulmuş kısmi NR işinin güvenli fence'i reddedildi");
        ranges[1]={}; result=T::ValidateSubmission(ranges,one,1);
        Require(result.safe && result.samples==0, "Bitmemiş NR aralığı süre üretmiş");
        ranges[0]={}; Require(!T::ValidateSubmission(ranges,one,1).safe, "Hiç kaydedilmemiş iş tamamlanmış sayıldı");
        ranges[0]={101,202};
        T::MarkDiscarded(ranges,101,false);
        Require(!T::AllDiscarded(ranges), "Başarısız Reset sorguları boşalttı");
        T::MarkDiscarded(ranges,101,true);
        Require(!T::AllDiscarded(ranges), "Tüketici resetlenmeden sorgular tekrar kullanılabilir sayıldı");
        T::MarkDiscarded(ranges,202,true);
        Require(T::AllDiscarded(ranges), "Bütün kaydedilen listelerin başarılı reseti reddedildi");
        Require(!T::ValidateSubmission(ranges,both,2).safe, "Resetlenmiş kayıt yeni sunuma bağlandı");
        std::cout<<"GPU zamanlama sunum planı: "<<checks<<" CPU kontrolü başarılı. GPU çalıştırılmadı.\n";
        return 0;
    }
    catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
