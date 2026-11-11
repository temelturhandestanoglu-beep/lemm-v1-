#include "../OptiScaler/dlssnr/amd/FoveationLifetime.h"
#include <cstdint>
#include <iostream>
#include <stdexcept>

namespace Fov=AmdPreSr::Foveation;
static unsigned checks=0;
static void Require(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
int main()
{
    try
    {
        Fov::Lease lease;
        Require(lease.CanReuse(0), "Boş slot kullanılamıyor");
        lease.Record(1);
        Require(!lease.Record(1,1000), "Tamamlanmamış slotta yeni kayıt başlatıldı");
        Require(!lease.CanReuse(UINT64_MAX), "Kaydedilen iş tamamlanmış sayıldı");
        Require(!lease.CanReuse(1000), "Fence olmadan kare sayısı completion sayıldı");
        lease.Seal(1);
        lease.Signal(7,true);
        Require(!lease.CanReuse(7), "Yeniden sunulabilir komut listesi serbest bırakıldı");
        lease.Reset(1,false);
        Require(!lease.CanReuse(7), "Başarısız Reset emeklilik kanıtı sayıldı");
        lease.Reset(1,true);
        Require(!lease.CanReuse(6), "GPU tamamlanmadan kaynak tekrar kullanıldı");
        Require(lease.CanReuse(7), "Başarılı Reset+gerçek fence tamamlanması reddedildi");
        Require(!lease.CanReuse(UINT64_MAX), "Kaldırılmış cihaz completion sayıldı");

        lease={}; lease.Record(1); lease.Seal(3); lease.Signal(10,true);
        lease.Reset(1,true);
        Require(!lease.CanReuse(10), "İkinci komut listesi kaynaklarını erken bıraktı");
        lease.Reset(2,true);
        Require(lease.CanReuse(10), "Üretici+tüketici reseti ve fence reddedildi");

        lease={}; lease.Record(1); lease.Seal(3); lease.Reset(1,true); lease.Reset(2,true);
        Require(lease.CanReuse(0), "Hiç sunulmamış ve tamamen resetlenmiş kayıt bırakılmadı");

        lease={}; lease.Record(1); lease.Seal(1); lease.Signal(20,true); lease.Signal(21,true); lease.Reset(1,true);
        Require(!lease.CanReuse(20) && lease.CanReuse(21), "Tekrar sunumda eski fence değeri kullanıldı");

        lease={}; lease.Record(1); lease.Seal(1); lease.Signal(30,false); lease.Reset(1,true);
        Require(!lease.CanReuse(100000), "Başarısız Signal sonrası slot kullanıldı");
        lease.Signal(31,true);
        Require(!lease.CanReuse(100000), "Sonraki Signal zehirlenmiş slotu akladı");
        Require(!lease.Record(1,100000), "Zehirlenmiş slotta yeni kayıt başlatıldı");

        lease={}; lease.Record(1); lease.Seal(1); lease.Signal(0,true); lease.Reset(1,true);
        Require(!lease.CanReuse(100), "Sıfır fence completion sayıldı");
        lease={}; lease.Record(1); lease.Seal(1); lease.Signal(UINT64_MAX,true); lease.Reset(1,true);
        Require(!lease.CanReuse(UINT64_MAX), "Fence taşması reddedilmedi");
        lease={}; lease.Record(1); lease.Seal(1); lease.Signal(50,true); lease.Signal(49,true); lease.Reset(1,true);
        Require(!lease.CanReuse(100), "Geri giden fence hedefi kabul edildi");
        lease={}; lease.Record(1); lease.Signal(1,true); lease.Reset(1,true);
        Require(!lease.CanReuse(1), "Bitmemiş kaydın erken sunumu başarı sayıldı");
        lease={}; lease.Record(1); lease.Seal(1); lease.Poison(); lease.Reset(1,true);
        Require(!lease.CanReuse(100), "Bilinmeyen sahiplik tamamlanmış sayıldı");
        lease={}; lease.Record(1); lease.Reset(1,true);
        Require(!lease.CanReuse(100), "Mühürlenmemiş kaydın olası tüketici listesi bırakıldı");

        struct Owner {unsigned calls=0; int tail=0; void End(int value){++calls;tail=value;}} owner;
        int list=1;
        {
            Fov::RecordScope scope{&owner,[&]{return list;}};
            list=2; // The consumer replaces the producer after the model's Record.
        }
        Require(owner.calls==1 && owner.tail==2, "Kayıt koruyucusu son tüketiciyi mühürlemedi");
        try
        {
            Fov::RecordScope scope{&owner,[&]{return list;}};
            list=3;
            throw std::runtime_error("sağlayıcı hatası");
        }
        catch(const std::exception&){}
        Require(owner.calls==2 && owner.tail==3, "Sağlayıcı istisnası kaynak sahipliğini açık bıraktı");
        {
            Fov::RecordScope scope{&owner,[&]{return list;}};
            scope.Finish(); scope.Finish();
        }
        Require(owner.calls==3, "Açık bitirme aynı kaydı tekrar mühürledi");
        {
            Fov::RecordScope scope{static_cast<Owner*>(nullptr),[&]{return list;}};
        }
        Require(owner.calls==3, "Kapalı yol kayıt koruyucusu çalıştırdı");
        std::cout<<"Odaklı NR kaynak ömrü kontrolleri: "<<checks<<" başarılı. Gerçek D3D12 çalıştırılmadı.\n";
        return 0;
    }
    catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
