#pragma once
#include <menu/GameAdviceLive.h>

namespace GameAdvice
{
struct Language
{
    bool tr;
    template<class Char> const char* operator()(const char* en, const Char* turkish) const
    {
        return tr ? reinterpret_cast<const char*>(turkish) : en;
    }
};
inline void Line(const char* message) { ImGui::TextWrapped("%s", message); }
inline const char* Name(Field field, Language t)
{
    switch (field)
    {
    case Field::Pass: return t("Pass",u8"Geçiş");
    case Field::Power: return t("Sade strength",u8"Sade gücü");
    case Field::Profile: return t("Profile",u8"Profil");
    case Field::Amount: return t("Profile strength",u8"Profil gücü");
    default: return "-";
    }
}
inline const char* Look(unsigned i, Language t)
{
    return i == 0 ? t("Original",u8"Orijinal") : i == 1 ? t("Balanced Cinema",u8"Dengeli Sinema") :
           i == 2 ? "Full N" : "?";
}
inline const char* Reason(Stop stop, Language t)
{
    switch (stop)
    {
    case Stop::Waiting: return t("Waiting for three current sources and fresh NR data.",
                                 u8"Üç güncel kaynak ve yeni NR bilgisi bekleniyor.");
    case Stop::Focus: return t("Game window not in focus.",u8"Oyun penceresi odakta değil.");
    case Stop::Route: return t("API or upscaling route unverified.",u8"API veya yükseltme yolu doğrulanamadı.");
    case Stop::Dimensions: return t("Input and output sizes do not match this NR stage.",
                                    u8"Giriş ve çıkış boyutları bu NR noktasıyla eşleşmiyor.");
    case Stop::Hardware: return t("Physical adapter or memory unknown.",u8"Fiziksel kart veya bellek bilinmiyor.");
    case Stop::Colour: return t("Unverified colour or linear signal. Preserve colour settings.",
                                u8"Renk doğrulanmadı veya sinyal doğrusal. Renk ayarlarını koruyun.");
    case Stop::Network: return t("Silver Optimized Quality with ACO is not confirmed. No model switch.",
                                 u8"ACO ile Silver Optimized Quality doğrulanmadı. Ağ korunuyor.");
    case Stop::Guides: return t("Motion, depth or history is limited. No temporal change.",
                                u8"Hareket, derinlik veya geçmiş sınırlı. Zamansal ayar korunuyor.");
    case Stop::Selection: return t("Only confirmed Sade or one real pass can be compared.",
                                   u8"Yalnız doğrulanmış Sade veya tek gerçek geçiş karşılaştırılabilir.");
    default: return t("Same network. Compare one value on a repeatable scene.",
                      u8"Aynı ağda, tekrarlanabilir bir sahnede tek değeri karşılaştırın.");
    }
}
inline const char* ColourName(Colour colour, Language t)
{
    return colour == Colour::HDR ? "HDR" : colour == Colour::SDR ? "SDR" :
           colour == Colour::Linear ? t("Linear / scRGB?",u8"Doğrusal / scRGB?") : "?";
}
inline void Details(const Live& live, const View& v, Language t)
{
    const auto& c = live.conditions;
    const auto& f = v.frame;
    const auto motion = Guide(f,c);
    const auto depth = DepthOf(f);
    const char* mv = motion == Motion::Engine ? t("Engine vectors",u8"Motor vektörleri") :
        motion == Motion::F5 ? t("F5 optical flow",u8"F5 optik akış") :
        motion == Motion::Optical ? t("Optical flow",u8"Optik akış") :
        motion == Motion::Refused ? t("Rejected",u8"Reddedildi") :
        motion == Motion::Jittered ? t("Jittered",u8"Jitter içeriyor") : "?";
    const char* z = depth == Depth::Real ? t("Real depth",u8"Gerçek derinlik") :
        depth == Depth::Synthetic ? t("Synthetic depth (0.5)",u8"Yapay derinlik (0,5)") :
        depth == Depth::Unverified ? t("Depth direction/use unverified",u8"Derinlik yönü/kullanımı belirsiz") :
        t("No verified depth",u8"Doğrulanmış derinlik yok");
    ImGui::TextWrapped("%s %s  /  %s %s", t("Game API",u8"Oyun API"), ApiName(c.origin),
                       t("Presentation",u8"Sunum"),ApiName(c.api));
    if (c.direct) Line(t("API inferred from native presentation.",u8"API doğrudan sunum yolundan çıkarıldı."));
    if (c.hostDefault) Line(t("Host SDR default. Display transfer unknown.",u8"Köprü SDR varsayılanı. Ekran aktarımı belirsiz."));
    if (c.bridge) Line(t("Translation or host bridge",u8"Çeviri veya yardımcı süreç köprüsü"));
    if (!live.engine.empty()) ImGui::TextWrapped("%s %s", t("Engine",u8"Motor"),live.engine.c_str());
    if (c.device) ImGui::TextWrapped("%s %s  %.1f GiB", t("Primary GPU",u8"Birincil GPU"),
                                    live.gpu.c_str(),double(c.vram)/1073741824.);
    Line(t("Free VRAM and pixel-level motion accuracy unknown.",
           u8"Boş VRAM ve piksel düzeyinde hareket doğruluğu bilinmiyor."));
    if (!v.valid) return;
    if (f.path == Path::Present)
        ImGui::TextWrapped("Present  %ux%u  ·  %s",f.width,f.height,
                           t("Final image. Internal render size unknown.",u8"Son görüntü. İç çözünürlük bilinmiyor."));
    else
        ImGui::TextWrapped("%s  %s  %ux%u -> %ux%u",f.path == Path::Before ? "Pre-SR" : "Post-SR",
                           live.scaler.empty() ? "?" : live.scaler.c_str(),c.renderW,c.renderH,c.outputW,c.outputH);
    if (c.dynamic) Line(t("Dynamic resolution",u8"Dinamik çözünürlük"));
    if (f.foveated) Line(t("Foveated input",u8"Merkez ağırlıklı giriş"));
    ImGui::TextWrapped("%s  /  %s",z,mv);
    ImGui::TextWrapped("%s %s / %s  ·  DXGI %u", t("Input / output",u8"Girdi / çıktı"),
                       ColourName(c.input,t),ColourName(c.output,t),f.format);
    if (v.modelKnown && v.model.modelWidth)
        ImGui::TextWrapped("NR  %ux%u  ·  %s",v.model.modelWidth,v.model.modelHeight,
            v.model.architecture == 0 ? "FP8" : v.model.architecture == 3 ? "RDNA2" : "RDNA3");
    if (v.modelKnown && InRange(v.model.gpuMedian,.001f,60000.f) && InRange(v.model.gpuP95,v.model.gpuMedian,60000.f))
        ImGui::TextWrapped("%s %.2f / %.2f ms",t("NR GPU median / P95",u8"NR GPU medyan / P95"),
                           v.model.gpuMedian,v.model.gpuP95);
    Line(t("No halo or trail measurement. No filter changes.",u8"Hale ve iz ölçülmedi. Filtreler değişmez."));
}

struct Comparison
{
    Scene scene {};
    Choice a {}, b {};
    Timing first {}, second {};
    uint64_t request = 0;
    LemmyBench222::Setup initial {};
    bool pending = false, sideB = false, rejected = false;
    bool matched = false;
    bool preferB = false;

    void Arm(const Scene& s, const Choice& choice, bool isB)
    {
        auto& meter = LemmyBench222::panel;
        if (meter.Ticking() || meter.worker.busy.load(std::memory_order_acquire)) return;
        if (scene != s || (!isB && a != choice)) *this = {};
        scene = s;
        sideB = isB;
        (isB ? b : a) = choice;
        (isB ? second : first) = {};
        matched = preferB = false;
        pending = true;
        rejected = false;
        meter.Arm();
        request = meter.request;
    }
    void Cancel()
    {
        auto& meter = LemmyBench222::panel;
        if (pending && request == meter.request && meter.Ticking())
            meter.phase = LemmyBench222::Phase::Cancelling;
        *this = {};
    }
    void Poll(const Scene& s, const Choice& choice)
    {
        auto& meter = LemmyBench222::panel;
        if (!pending || meter.Ticking() || meter.worker.busy.load(std::memory_order_acquire)) return;
        pending = false;
        rejected = true;
        if (meter.phase != LemmyBench222::Phase::Done || (!meter.worker.copy && !meter.worker.success) ||
            request != meter.request || scene != s || choice != (sideB ? b : a)) return;
        auto setup = meter.initial;
        if (!setup.neural || setup.divider || setup.api != s.conditions.api || setup.passes != choice.mode ||
            setup.variant != choice.variant || setup.extrapolate != choice.extrapolate ||
            setup.profile != choice.profile || setup.profileStrength != choice.amount ||
            setup.strength != choice.power || setup.int4 != choice.silver || setup.aco != choice.aco ||
            setup.temporal != choice.temporal || setup.passCount != choice.passes ||
            setup.upscaler != s.conditions.upscaler || setup.width != s.conditions.outputW ||
            setup.height != s.conditions.outputH) return;
        // Keep measured stages and all ancillary settings comparable across A/B.
        setup.passes = setup.profile = 0;
        setup.strength = setup.profileStrength = 0;
        if ((sideB ? first : second).count && setup != initial) return;
        initial = setup;
        const auto& r = meter.worker.report;
        if (r.epoch != s.generation || r.stream != s.stream || r.width != s.width || r.height != s.height ||
            r.route != unsigned(s.path) || r.host != s.conditions.host) return;
        auto& target = sideB ? second : first;
        target = Cost(r);
        rejected = !target.count;
        if (!rejected) target.finished = meter.finished;
    }
};
inline void PrintTime(const char* label, Timing value, Language t)
{
    if (value.count)
        ImGui::TextWrapped("%s  %s %.2f ms  ·  P99 %.2f ms  ·  n=%u  ·  >50 ms %u",label,
                           t("Real mean",u8"Gerçek kare ort."),value.mean,value.p99,value.count,value.gaps);
}

struct Session
{
    Series series;
    Scene scene {};
    Choice choice {};
    uint64_t since = 0, lastDraw = 0, lockOwner = 0, profileKey = 0;
    int frame = -1;
    unsigned locks = 0;
    Edit draft {};
    Trial<Config> trial;
    Comparison comparison;
    Record saved {};
    ResultCode message {};
    bool conflict = false;

    void ResetDraft()
    {
        series.count = 0;
        draft = {};
    }
    Stop Observe(const View& v, const Scene& next, Choice current, uint64_t now, int draw)
    {
        if (next.game && next.game != lockOwner)
        {
            locks = 0;
            lockOwner = next.game;
        }
        if (next != scene || current != choice || now < lastDraw || now-lastDraw >= 1000 || draw != frame+1)
            ResetDraft();
        if (comparison.scene != next || (!trial.active && !comparison.pending && comparison.a != current))
            comparison.Cancel();
        scene = next;
        choice = current;
        frame = draw;
        lastDraw = now;
        if (!series.count) since = v.stamp;
        const bool stable = current.on && series.Observe(v,now,0);
        if (!stable) draft = {};
        // A newly selected pass must see a new runtime poll, not just a new receipt.
        return Check(v,next.conditions,current,now,stable && v.model.when >= since);
    }
};
inline Session session;
inline Profiles profiles;

inline void Personal(Session& s, uint64_t key, Language t, bool ready)
{
    if (!key)
    {
        Line(t("Session only. No verified game key.",u8"Yalnız oturum. Oyun kimliği doğrulanamadı."));
        return;
    }
    if (profiles.busy.load(std::memory_order_acquire))
    {
        Line(t("Processing local preference…",u8"Yerel tercih işleniyor…"));
        return;
    }
    if (profiles.key == key)
    {
        s.message = profiles.result.status;
        s.saved = profiles.result;
        s.draft = {};
        profiles.key = 0;
    }
    switch (s.message)
    {
    case ResultCode::Conflict: Line(t("Record changed. Reload first.",u8"Kayıt değişti. Önce tekrar okuyun.")); break;
    case ResultCode::Corrupt: Line(t("Invalid record. Nothing applied.",u8"Kayıt geçersiz. Uygulanmadı.")); break;
    case ResultCode::Missing: Line(t("No saved choice.",u8"Kayıt bulunamadı.")); break;
    case ResultCode::Forgotten: Line(t("Record removed.",u8"Danışman kaydı silindi.")); break;
    case ResultCode::Error: Line(t("File operation failed.",u8"Dosya işlemi başarısız.")); break;
    case ResultCode::Saved: Line(t("Saved locally.",u8"Yerel kayıt tamamlandı.")); break;
    default: break;
    }
    Line(t("Local preference only. No automatic application or INI edits.",
           u8"Yalnız yerel tercih. Açılışta uygulanmaz, INI değişmez."));
    const auto a = s.choice;
    if (ImGui::Button(t("Read preference",u8"Kaydı oku"))) profiles.Submit(key,Command::Load,0,{});
    if (ready && s.message != ResultCode::Conflict && s.message != ResultCode::Corrupt &&
        ImGui::Button(t("Save for this game",u8"Bu oyuna kaydet")))
        profiles.Submit(key,Command::Save,s.saved.version,{a.mode,a.profile,a.power,a.amount,s.locks});
    if (!s.saved.version) return;
    const auto p = s.saved.value;
    ImGui::TextWrapped("%s  %s %.2f  ·  %s %.0f%%", t("Saved",u8"Kayıt"),p.mode ? "Sade" : t("Real",u8"Gerçek"),
                       p.power,Look(p.profile,t),p.amount*100);
    if (!s.trial.active)
    {
        if (ImGui::Button(t("Recall locks",u8"Kilitleri al"))) { s.locks = p.locks; s.draft = {}; }
        for (auto e : {Edit{Field::Pass,float(p.mode)},Edit{Field::Power,p.power},
                       Edit{Field::Profile,float(p.profile)},Edit{Field::Amount,p.amount}})
        {
            if (!Allowed(a,s.locks,e) || (e.field == Field::Power && !p.mode)) continue;
            ImGui::PushID(int(e.field));
            if (ImGui::SmallButton(Name(e.field,t))) s.draft = e;
            ImGui::PopID();
        }
        Line(t("Pick a saved value to preview.",u8"Önizlemek için kayıtlı bir değer seçin."));
    }
    if (ImGui::Button(t("Forget this game",u8"Bu oyunu unut"))) profiles.Submit(key,Command::Forget,s.saved.version,{});
}

inline void EditOne(Session& s, Language t)
{
    const auto a = s.choice;
    Line(t("Model fixed for A/B. Lock individual values below.",
           u8"A/B boyunca ağ sabit. İstediğiniz değeri kilitleyin."));
    for (auto f : {Field::Pass,Field::Power,Field::Profile,Field::Amount})
    {
        ImGui::PushID(int(f));
        ImGui::TextWrapped("%s",Name(f,t));
        const bool locked = (s.locks & Bit(f)) != 0;
        if (ImGui::SmallButton(locked ? t("Unlock",u8"Kilidi aç") : t("Lock",u8"Kilitle")))
        {
            s.locks ^= Bit(f);
            if (s.draft.field == f) s.draft = {};
        }
        if (!locked)
        {
            if (f == Field::Pass && Allowed(a,s.locks,{f,1}) && ImGui::SmallButton("Sade")) s.draft = {f,1};
            if (f == Field::Pass && Allowed(a,s.locks,{f,0}) && ImGui::SmallButton(t("One real pass",u8"Tek gerçek geçiş")))
                s.draft = {f,0};
            if (f == Field::Power && a.Sade())
            {
                if (ImGui::SmallButton("Sade 2.00")) s.draft = {f,2};
                if (ImGui::SmallButton(t("Sade 3.00 test",u8"Sade 3.00 deneyi"))) s.draft = {f,3};
            }
            if (f == Field::Profile)
                for (unsigned i = 0; i <= 2; ++i)
                    if (i != a.profile && ImGui::SmallButton(Look(i,t))) s.draft = {f,float(i)};
            if ((f == Field::Power && a.Sade()) || (f == Field::Amount && a.profile))
            {
                const bool power = f == Field::Power;
                float value = s.draft.field == f ? s.draft.value : power ? a.power : a.amount;
                ImGui::SetNextItemWidth(-1);
                if (ImGui::SliderFloat("##candidate",&value,power ? 1.f : 0.f,power ? 3.f : 1.f,
                                       "%.2f",ImGuiSliderFlags_AlwaysClamp)) s.draft = {f,value};
            }
        }
        ImGui::PopID();
    }
}
inline void Panel(Config& cfg, const State& state, const View& v, uint64_t now, bool tr,
                  bool basic = false, Probe probe = {})
{
    Language t {tr};
    auto& s = session;
    if (!ImGui::TreeNode(t("Game suggestions (preview)###gameAdvice",
                           u8"Oyuna göre öneri (önizleme)###gameAdvice")))
    {
        s.ResetDraft();
        return;
    }
    const auto live = probe(state,v);
    const auto& c = live.conditions;
    auto name = Leaf(state.gameExe);
    if (SharedHost(name))
    {
        Line(t("Shared legacy host",u8"Ortak oyun köprüsü"));
        name = live.name;
    }
    else if (!state.gameName.empty()) name = state.gameName;
    if (!name.empty()) ImGui::TextWrapped("%.*s",int(name.size()),name.data());
    else Line(t("Unidentified game",u8"Oyun belirlenemedi"));
    const auto a = ReadChoice(cfg);
    const auto scene = Describe(v,c,live.identity ? live.identity : c.host ? 0 : Index(name));
    if (s.profileKey != live.key)
    {
        s.profileKey = live.key;
        s.saved = {};
        s.message = {};
        s.ResetDraft();
    }
    const auto stop = s.Observe(v,scene,a,now,ImGui::GetFrameCount());
    const bool ready = stop == Stop::None;
    auto& ab = s.trial;
    auto& meter = s.comparison;
    if (ready) meter.Poll(scene,a);
    auto& benchmark = LemmyBench222::panel;
    const bool measuring = benchmark.Ticking() || benchmark.worker.busy.load(std::memory_order_acquire);
    const auto clock = LemmyBench222::Now();
    const bool fresh = ready && meter.first.Fresh(clock);
    const bool memoryMatches = cfg.MochizukiRenoSadeStrength.value_or(a.power) == a.power;
    const auto offer = Suggest(stop,a,s.locks,fresh && meter.a == a && (a.Sade() || memoryMatches) ?
                               meter.first : Timing{});
    // A suggested draft must still qualify at approval time. Manual edits have their own provenance.
    if (s.draft.suggested && (measuring || s.draft.field != offer.field || s.draft.value != offer.value))
        s.draft = {};
    const auto& n = v.model;
    const char* network = !Usable(v,now) ? "?" : n.optimized == 1 ? "Silver Optimized Quality" :
        n.optimized ? "Silver Optimized" : n.smallOptimized ? "Small Optimized" : t("Standard",u8"Standart");
    ImGui::TextWrapped("%s %s  /  %s %s",t("Requested",u8"İstenen"),a.silver ? "Silver Optimized" :
        cfg.MochizukiOriginalModel.value_or_default() ? "Silver" :
        cfg.MochizukiExperimental.value_or_default() ? "Small Optimized" : "Small",t("Active",u8"Etkin"),network);
    const char* method = !a.mode ? t("Real passes",u8"Gerçek geçişler") : a.Sade() ? "Sade" :
        a.extrapolate ? t("Extrapolation",u8"Ekstrapolasyon") : t("Other fast pass",u8"Diğer hızlı geçiş");
    ImGui::TextWrapped("%s %s  ·  %s %.0f%%",t("Current",u8"Mevcut"),method,Look(a.profile,t),a.amount*100);
    if (a.Sade()) ImGui::TextWrapped("Sade %.2f",a.power);
    if (ab.active)
        Line(ab.showingB ? t("B · Temporary choice",u8"B · Geçici seçim") : t("A · Original choice",u8"A · Önceki seçim"));
    else if (offer.field != Field::None)
        Line(t("Suggestion: compare Sade 2.00 against A. Same network, no long frame in A.",
               u8"Öneri · A ile Sade 2.00'ı karşılaştırın. Ağ aynı, A'da 50 ms üstü kare yok."));
    else if (a.Sade() && s.series.count >= 3)
        Line(!(s.locks & Bit(Field::Power)) && Recommend(v,true,a.power) == Advice::CompareTwo ?
             t("Keep Sade. Verify the path and timing before you compare Sade 2.00.",
               u8"Sade'yi koruyun. Sade 2.00 deneyi için önce görüntü yolunu ve süreleri doğrulayın.") :
             t("Keep Sade. No measured improvement.",u8"Sade'yi koruyun. Ölçülmüş iyileşme yok."));
    else Line(t("Keep current settings.",u8"Mevcut ayarları koruyun."));
    Line(Reason(stop,t));
    if (!a.on) Line(t("NR or model output disabled.",u8"NR veya model çıktısı kapalı."));
    if (ready && (s.locks & Bit(a.Sade() ? Field::Power : Field::Pass)))
        Line(t("Reference comparison locked.",u8"Referans karşılaştırması kilitli."));
    if (ready && (!a.Sade() && (a.reuse || a.variant || a.extrapolate || !memoryMatches)))
        Line(t("A pass switch would affect another choice. Keep your pass.",
               u8"Geçiş değişikliği başka bir seçimi etkiler. Geçişinizi koruyun."));
    if (ready && !c.host && !fresh && !ab.active && !measuring)
        Line(t("Measure A first for a cost-based suggestion.",u8"Maliyeti değerlendirmek için önce A'yı ölçün."));
    if (ready && fresh && meter.first.gaps)
        Line(t("A has frames over 50 ms. Repeat without loading screens.",
               u8"A'da 50 ms üstü kare var. Yükleme ekranı olmadan tekrarlayın."));
    if (c.host) Line(t("Host timing cannot establish game performance.",
                      u8"Yardımcı süreç ölçümü oyun hızını doğrulamaz."));
    Line(t("Cost · Visual gain and FPS change unverified. Stronger processing can affect detail.",
           u8"Maliyet · Kalite kazancı ve FPS farkı belirsiz. Daha yüksek güç ayrıntıyı değiştirebilir."));
    if (!basic || ImGui::TreeNode(t("Evidence###evidence",u8"Karar verileri###evidence")))
    {
        Details(live,v,t);
        if (basic) ImGui::TreePop();
    }
    if (meter.rejected) Line(t("Measurement rejected. Repeat in the same scene.",
                                u8"Ölçüm geçersiz. Aynı sahnede tekrarlayın."));
    if (meter.first.count || meter.second.count)
    {
        PrintTime("A",meter.first,t);
        PrintTime("B",meter.second,t);
        if (!fresh || (meter.second.count && (!meter.second.Fresh(clock) || meter.first.source != meter.second.source)))
            Line(t("Measurements are historical or not comparable.",u8"Ölçümler eski veya karşılaştırılamıyor."));
    }
    const bool consistent = !ab.active || (ab.Owns(cfg) && ab.scene == scene && a == (ab.showingB ? ab.b : ab.a));
    if (!consistent || s.conflict) Line(t("Context or choice changed. Manual changes take priority.",
                                           u8"Koşul veya seçim değişti. Elle düzenlenen değer öncelikli."));
    if (ready && consistent && !measuring && !c.host)
    {
        Line(t("Replay the same scene. Close the menu after arming. Warm-up 3 s, measure 90 s.",
               u8"Aynı sahneyi tekrarlayın. Ölçümü seçip menüyü kapatın. 3 sn ısınma, 90 sn ölçüm."));
        const bool isB = ab.active && ab.showingB;
        if (ImGui::Button(isB ? t("Measure B",u8"B'yi ölç") : t("Measure A",u8"A'yı ölç")))
            meter.Arm(scene,a,isB);
    }
    if (meter.pending && benchmark.Ticking())
        Line(t("Close the menu. Use Measurement to cancel.",u8"Menüyü kapatın. İptal için Ölçüm'ü kullanın."));
    if (ab.active)
    {
        if (consistent && fresh && meter.second.Fresh(clock) && meter.first.source == meter.second.source &&
            meter.a == ab.a && meter.b == ab.b)
        {
            Line(t("Same scene and camera? Mark your visual preference.",
                   u8"Sahne ve kamera aynıysa görsel tercihinizi belirtin."));
            if (ImGui::SmallButton(t("Prefer A",u8"A daha iyi"))) { meter.matched = true; meter.preferB = false; }
            if (ImGui::SmallButton(t("Prefer B",u8"B daha iyi"))) { meter.matched = true; meter.preferB = true; }
            if (meter.matched)
            {
                const bool costlier = meter.second.mean > meter.first.mean || meter.second.p99 > meter.first.p99 ||
                                      meter.second.gaps > meter.first.gaps;
                Line(!meter.preferB ? t("Keep A by preference.",u8"Tercihiniz A. A'yı koruyun.") : costlier ?
                    t("B preferred, but a frame-time measure worsened. Keep A and repeat.",
                      u8"B'yi seçtiniz. Bir süre ölçütü kötüleşti. A'yı koruyup tekrarlayın.") :
                    t("B fits your preference in this run. Repeat before saving.",
                      u8"Bu koşuda B tercihinize uyuyor. Kaydetmeden önce tekrarlayın."));
            }
        }
        if (consistent && ready && !benchmark.Ticking() &&
            ImGui::Button(ab.showingB ? t("Show A",u8"A'ya dön") : t("Show B",u8"B'yi dene")))
        {
            s.conflict = !ab.Switch(cfg,scene,stop);
            s.ResetDraft();
        }
        if (consistent && ready && ab.showingB && !benchmark.Ticking() &&
            ImGui::Button(t("Keep B this session",u8"Oturumda B'yi tut")))
        {
            ab.active = ab.showingB = false;
            s.ResetDraft();
            meter.Cancel();
        }
        else if (ImGui::Button(t("Undo / end A/B",u8"Geri al / A/B bitir")))
        {
            s.conflict = !ab.Undo(cfg);
            s.ResetDraft();
            meter.Cancel();
        }
    }
    else
    {
        if (!measuring && offer.field != Field::None && ImGui::Button(t("Preview suggestion",u8"Öneriyi incele")))
            s.draft = {offer.field,offer.value,true};
        if (ImGui::TreeNode(t("Edit or lock###editAdvice",u8"Düzenle veya kilitle###editAdvice")))
        {
            EditOne(s,t);
            ImGui::TreePop();
        }
    }
    if (ImGui::TreeNode(t("Game preference###personal",u8"Oyun tercihi###personal")))
    {
        Personal(s,live.key,t,ready && consistent && !measuring && a == ReadChoice(cfg));
        ImGui::TreePop();
    }
    if (!ab.active && s.draft.field != Field::None)
    {
        const auto e = s.draft;
        const bool memory = e.field != Field::Pass || e.value == 0 || memoryMatches;
        if (e.field == Field::Profile && InRange(e.value,0,2))
            ImGui::TextWrapped("B  %s -> %s",Look(a.profile,t),Look(unsigned(e.value),t));
        else if (e.field == Field::Pass && e.value == 0) Line(t("B  Sade -> One real pass",u8"B  Sade -> Tek gerçek geçiş"));
        else if (e.field == Field::Pass) ImGui::TextWrapped("B  %s -> Sade %.2f",method,a.power);
        else ImGui::TextWrapped("B  %s %.2f -> %.2f",Name(e.field,t),e.field==Field::Power ? a.power : a.amount,e.value);
        if (e.field == Field::Profile && a.amount == 0)
            Line(t("Profile at zero. Independent protections remain active.",
                   u8"Profil gücü sıfır. Bağımsız korumalar açık kalabilir."));
        if (!memory) Line(t("Sade has a different saved strength. Keep the current pass.",
                            u8"Kayıtlı Sade gücü farklı. Geçiş korunuyor."));
        if (!ready) Line(t("Draft only. Evidence incomplete.",u8"Yalnız taslak. Veri eksik."));
        if (ready && memory && Allowed(a,s.locks,e) && !benchmark.Ticking() &&
            ImGui::Button(t("Approve and try B",u8"Onayla ve B'yi dene")))
        {
            s.conflict = !ab.Start(cfg,scene,a,s.locks,e,stop,true);
            meter.second = {};
            s.ResetDraft();
        }
        if (ImGui::SmallButton(t("Discard",u8"Vazgeç"))) s.draft = {};
    }
    ImGui::TreePop();
}
}
