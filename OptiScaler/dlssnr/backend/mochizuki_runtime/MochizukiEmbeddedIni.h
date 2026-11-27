#pragma once
#include "MochizukiSettingsMigration.h"

namespace mochi::settings110 {
// NR Control edits its cached line/index view. Replay only its explicit edits against the exact source snapshot
// before a compare-and-publish transaction, preserving comments, unknown keys, BOM and each original terminator.
class EditJournal {
    enum class Kind { Set, Rename, Remove };
    struct Edit {Kind kind;std::string section,key,value;};
    std::string original_;
    std::vector<Edit> edits_;
    static std::string SectionEdit(const std::string& original,const Edit& edit)
    {
        auto lines=Lines(original);const auto wanted=Lower(edit.section);
        for(size_t i=0;i<lines.size();++i){
            const auto content=Content(lines[i].text);
            if(content.empty()||content.front()!='['||
               Lower(Trim(content.substr(1,content.find(']')-1)))!=wanted)continue;
            if(edit.kind==Kind::Rename){
                auto& line=lines[i].text;const auto open=line.find('['),close=line.find(']',open);
                line=line.substr(0,open+1)+edit.value+line.substr(close);
            }else{
                auto begin=i,end=i+1;
                while(end<lines.size()){
                    const auto next=Content(lines[end].text);
                    if(!next.empty()&&next.front()=='[')break;
                    ++end;
                }
                if(begin>0&&Trim(lines[begin-1].text).empty())--begin;
                lines.erase(lines.begin()+static_cast<std::ptrdiff_t>(begin),lines.begin()+static_cast<std::ptrdiff_t>(end));
            }
            break; // Same section-operation semantics as upstream Ini; Set updates duplicate keys consistently.
        }
        std::string result;for(const auto& line:lines)result+=line.text+line.ending;return result;
    }
public:
    void Reset(std::string original){original_=std::move(original);edits_.clear();}
    const std::string& Original()const{return original_;}
    void Set(const std::string& section,const std::string& key,const std::string& value)
    {edits_.push_back({Kind::Set,section,key,value});}
    void Rename(const std::string& from,const std::string& to)
    {edits_.push_back({Kind::Rename,from,{},to});}
    void Remove(const std::string& section){edits_.push_back({Kind::Remove,section,{},{}});}
    std::string Edited()const
    {
        auto text=original_;
        for(const auto& edit:edits_)text=edit.kind==Kind::Set?Put(text,edit.section,edit.key,edit.value):SectionEdit(text,edit);
        return text;
    }
};
} // namespace mochi::settings110
