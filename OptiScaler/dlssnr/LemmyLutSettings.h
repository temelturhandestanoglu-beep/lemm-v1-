#pragma once
#include "LemmyLut.h"
#include <cctype>
#include <iomanip>
#include <locale>
#include <set>

namespace LemmyLut {
struct Request {
    std::string file;
    float strength = 1;
    int input = 0;
    bool enabled = true;
    bool operator==(const Request&) const = default;
};
struct Settings {
    bool enabled = false;
    std::vector<Request> layers;
    bool operator==(const Settings&) const = default;
};
inline bool ReservedDeviceStem(std::string stem)
{
    stem=stem.substr(0,stem.find('.'));
    while(!stem.empty()&&stem.back()==' ')stem.pop_back();
    for(char& c:stem)if(c>='A'&&c<='Z')c=char(c-'A'+'a');
    if(stem=="con"||stem=="prn"||stem=="aux"||stem=="nul"||stem=="conin$"||stem=="conout$")return true;
    if(stem.size()<4||(stem.substr(0,3)!="com"&&stem.substr(0,3)!="lpt"))return false;
    const auto suffix=stem.substr(3);
    return (suffix.size()==1&&suffix[0]>='1'&&suffix[0]<='9')||suffix=="¹"||suffix=="²"||suffix=="³";
}
inline bool SafeCubeName(const std::string& name)
{
    if (name.empty() || name.size() > 240 || name.back() == ' ' || name.back() == '.' ||
        name.find_first_of("/\\:<>\"|?*\r\n") != std::string::npos) return false;
    for (unsigned char c : name) if (c < 32 || c == 127) return false;
    std::string lower = name;
    for (char& c : lower) if(c>='A'&&c<='Z')c=char(c-'A'+'a');
    if (lower.size() < 6 || lower.substr(lower.size()-5) != ".cube") return false;
    return !ReservedDeviceStem(lower);
}
inline constexpr const char* FilmReference="@lemmylevni-film-v1";
inline bool IsBuiltinFilmReference(const std::string& reference){return reference==FilmReference;}
inline bool SafeLutReference(const std::string& reference){return IsBuiltinFilmReference(reference)||SafeCubeName(reference);}
inline bool ValidSettings(const Settings& settings)
{
    if (settings.layers.size()>4) return false;
    for (const auto& r : settings.layers)
        if ((!r.file.empty() && !SafeLutReference(r.file)) || !Finite(r.strength) ||
            r.strength<0 || r.strength>1 || (r.input!=0 && r.input!=1)) return false;
    return true;
}
inline bool ParseSettings(const std::string& text, Settings& output, std::string& error)
{
    auto fail=[&](const char* message){error=message;return false;};
    if (text.size()>65536 || text.find('\0')!=std::string::npos)
        return fail("LUT ayar dosyası boyut sınırını aşıyor veya bozuk.");
    Settings next; next.layers.resize(4);
    unsigned count=0;
    std::istringstream input(text);std::string line;
    std::set<std::string> seen;
    while (std::getline(input,line)) {
        if (!line.empty() && line.back()=='\r') line.pop_back();
        if (line.size()>4096) return fail("LUT ayar satırı çok uzun.");
        if (line.empty() || line[0]=='[' || line[0]==';' || line[0]=='#') continue;
        const auto equals=line.find('=');
        if (equals==std::string::npos) return fail("LUT ayar satırı geçersiz.");
        const auto key=line.substr(0,equals),value=line.substr(equals+1);
        if (!seen.insert(key).second) return fail("LUT ayarı birden fazla tanımlanmış.");
        const auto boolean=[&](bool& destination){
            if (value!="0" && value!="1") return false;
            destination=value=="1";return true;
        };
        if (key=="Enabled" && !boolean(next.enabled)) return fail("Genel LUT anahtarı geçersiz.");
        if (key=="Count") {
            const auto parsed=std::from_chars(value.data(),value.data()+value.size(),count);
            if (parsed.ec!=std::errc{} || parsed.ptr!=value.data()+value.size() || count>4)
                return fail("LUT katman sayısı geçersiz.");
        }
        for (unsigned i=0;i<4;++i) {
            auto& r=next.layers[i];const auto suffix=std::to_string(i+1);
            if (key=="File"+suffix) {
                if (!value.empty() && !SafeLutReference(value)) return fail("LUT dosya adı güvenli değil.");
                r.file=value;
            }
            if (key=="Strength"+suffix && (!Float(value,r.strength) || r.strength<0 || r.strength>1))
                return fail("LUT kuvveti geçersiz.");
            if (key=="Input"+suffix) {
                if (value!="0" && value!="1") return fail("LUT girdi uzayı geçersiz.");
                r.input=value=="1"?1:0;
            }
            if (key=="LayerEnabled"+suffix && !boolean(r.enabled)) return fail("LUT katman anahtarı geçersiz.");
        }
    }
    next.layers.resize(count);
    output=std::move(next);error.clear();return true;
}
inline std::string SerializeSettings(const Settings& settings)
{
    if (!ValidSettings(settings)) return {};
    std::ostringstream text;text.imbue(std::locale::classic());text<<std::setprecision(9);
    text<<"[PostNRLUT]\nEnabled="<<settings.enabled<<"\nCount="<<settings.layers.size()<<'\n';
    for (size_t i=0;i<settings.layers.size();++i) {
        const auto& r=settings.layers[i];const auto index=i+1;
        text<<"File"<<index<<'='<<r.file<<"\nStrength"<<index<<'='<<r.strength
            <<"\nInput"<<index<<'='<<r.input<<"\nLayerEnabled"<<index<<'='<<r.enabled<<'\n';
    }
    return text.str();
}
} // namespace LemmyLut
