#pragma once
#include "LemmyLutSettings.h"

namespace LemmyLut {
// Session ownership is intentionally lost permanently after a user edit to this layer.
// Copy this small object before staging; publish the copy only after successful preparation.
class LookSession {
    bool owned=false;
    size_t index=0;
    static bool Unedited(const Request& layer) noexcept {
        return IsBuiltinFilmReference(layer.file)&&layer.strength==.75f&&layer.input==0&&layer.enabled;
    }
public:
    void Clear() noexcept {owned=false;}
    void Observe(const Settings& current) noexcept {
        if(!owned)return;
        if(index>=current.layers.size()||!Unedited(current.layers[index])){Clear();return;}
        size_t count=0;
        for(const auto& layer:current.layers)if(IsBuiltinFilmReference(layer.file))++count;
        if(count!=1)Clear();
    }
    bool StageFilm(const Settings& current,Settings& next,std::string& error) {
        if(!ValidSettings(current)){error="LUT ayarları geçersiz; Film eklenmedi.";return false;}
        for(const auto& layer:current.layers)if(IsBuiltinFilmReference(layer.file)){
            error="Film renk ve ton LUT’u zaten mevcut; mevcut katman korunuyor.";return false;
        }
        if(current.layers.size()>=4){error="Dört LUT katmanı dolu; Film eklemek için bir katmanı kaldırın.";return false;}
        auto staged=current;
        staged.layers.push_back({FilmReference,.75f,0,true});
        next=std::move(staged);index=next.layers.size()-1;owned=true;error.clear();return true;
    }
    bool StageUndo(const Settings& current,Settings& next,std::string& error) {
        // Inspect a copy so allocation failure cannot alter live ownership.
        auto ownership=*this;ownership.Observe(current);
        if(!ownership.owned){error="Geri alınabilecek, değiştirilmemiş bir Film katmanı yok.";return false;}
        auto staged=current;staged.layers.erase(staged.layers.begin()+index);
        next=std::move(staged);Clear();error.clear();return true;
    }
};
} // namespace LemmyLut
