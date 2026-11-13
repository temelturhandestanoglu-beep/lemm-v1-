#pragma once
#include <atomic>
#include <mutex>
#include <string>
namespace Lemmylevni::NrCapture {
inline std::atomic<bool> Requested{false},Busy{false},Unavailable{false};
inline std::mutex uiMutex;
inline std::string uiStatus="Kayıt başlatılmadı.";
inline void Status(std::string value){std::lock_guard lock(uiMutex);uiStatus=std::move(value);}
inline std::string Status(){std::lock_guard lock(uiMutex);return uiStatus;}
inline void Request(){if(Unavailable){Status("Önceki kayıt güvenle sonlanmadı. Yeni kayıt için oyunu yeniden başlatın.");return;}bool expected=false;if(Busy.compare_exchange_strong(expected,true)){Requested=true;Status("Sekiz gerçek NR karesi bekleniyor. İlk karede NR geçmişi sıfırlanacak.");}}
}
