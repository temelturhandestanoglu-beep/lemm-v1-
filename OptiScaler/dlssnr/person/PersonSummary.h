#pragma once
#include "PersonFiles.h"
#include "PersonSettings.h"
#include "../Status222.h"

namespace DlssNr::Person
{
template<class Config, class Query>
Availability Summary(Config& c, const Status222::View& v, bool beforeSr, uint64_t now, Query health)
{
    if (!c.NrPersonPartition.value_or_default() || !c.DlssNrEnabled.value_or_default())
        return Availability::Off;
    if (v.valid ? v.frame.path != Status222::Path::Before : !beforeSr)
        return Availability::Unsupported;
    const Settings controls { c.NrPersonStrength.value_or_default(), c.NrPersonDetailGain.value_or_default(),
                              c.NrPersonDebugMask.value_or_default() };
    if (!Wanted(true, false, PassCount(c), controls))
        return Availability::Ineffective;
    const int model = std::clamp(c.NrPersonModel.value_or_default(), 0, 2);
    const auto state = health(model, c.NrFaceInputSize.value_or_default());
    if (state == Availability::Ready && v.valid && v.frame.result && v.frame.realDepth && v.frame.motion &&
        v.frame.receipt.output == Status222::Output::Current && v.frame.personModel == model &&
        v.frame.personMaskUntil > now)
        return Availability::Applied;
    return state;
}

inline const char* Utf8(const char8_t* text) { return reinterpret_cast<const char*>(text); }
inline const char* Describe(Availability state, bool tr)
{
    switch (state)
    {
    case Availability::Off: return tr ? Utf8(u8"Kişi koruması kapalı.") : "Person protection off.";
    case Availability::Unsupported: return tr ? Utf8(u8"Kişi koruması yalnız yükseltme öncesinde çalışır.") :
                                                "Person protection requires Pre-SR.";
    case Availability::Ineffective: return tr ? Utf8(u8"Kişi koruması tek geçişte etkisiz. Gücü veya ayrıntıyı azaltın ya da maskeyi gösterin.") :
                                                "Person protection ineffective in one pass. Lower strength or detail, or show the mask.";
    case Availability::MissingWorker: return tr ? Utf8(u8"İsteğe bağlı person-model/person-worker.exe eksik.") :
                                                  "Missing optional person-model/person-worker.exe.";
    case Availability::MissingRuntime: return tr ? Utf8(u8"person-model/onnxruntime.dll eksik.") : "Missing person-model/onnxruntime.dll.";
    case Availability::MissingModel: return tr ? Utf8(u8"Seçili kişi modeli eksik.") : "The selected person model is missing.";
    case Availability::ReadError: return tr ? Utf8(u8"Kişi dosyası okunamıyor. Erişimi kontrol edin.") : "Cannot read a person file. Check access.";
    case Availability::Empty: return tr ? Utf8(u8"Kişi dosyası boş. Kurulumu kontrol edin.") : "Empty person file. Check the installation.";
    case Availability::Failed: return tr ? Utf8(u8"Kişi yardımcı süreci durdu. Dosyaları denetleyip yeniden kontrol edin.") :
                                           "Person worker failed. Check files and retry.";
    case Availability::Installed: return tr ? Utf8(u8"Kişi dosyaları okunabilir. Yardımcı henüz başlamadı.") :
                                              "Person files readable. Worker not started yet.";
    case Availability::Loading: return tr ? Utf8(u8"Kişi modeli yükleniyor.") : "Loading person model.";
    case Availability::Ready: return tr ? Utf8(u8"Kişi modeli hazır. Geçerli maske bekleniyor.") : "Person model ready. Waiting for a valid mask.";
    case Availability::Applied: return tr ? Utf8(u8"Son örnekte geçerli kişi maskesi uygulandı.") : "Valid person mask applied in the last sample.";
    default: return tr ? Utf8(u8"Kişi dosyaları henüz denetlenmedi.") : "Person files not checked yet.";
    }
}
inline const char* FileLabel(File value, bool tr)
{
    switch (value)
    {
    case File::Missing: return tr ? Utf8(u8"Eksik") : "Missing";
    case File::Empty: return tr ? Utf8(u8"Boş") : "Empty";
    case File::Unreadable: return tr ? Utf8(u8"Okunamadı") : "Unreadable";
    case File::Readable: return tr ? Utf8(u8"Okunabilir") : "Readable";
    default: return tr ? Utf8(u8"Denetlenmedi") : "Unchecked";
    }
}
} // namespace DlssNr::Person
