#pragma once
#include "LemmylevniSettingsCore.h"
#include <utility>

namespace lemmy::document {
inline std::string Key(const std::string& text)
{
    auto key = detail::KeyOf(text);
    return key == "resetwarmup" ? "resetwarm-up" : key;
}
inline std::vector<std::string> Lines(const std::string& text)
{
    std::vector<std::string> lines;
    size_t start = 0;
    while (start < text.size())
    {
        const auto end = text.find('\n', start);
        auto line = text.substr(start, end == std::string::npos ? end : end - start);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        lines.push_back(std::move(line));
        if (end == std::string::npos) break;
        start = end + 1;
    }
    return lines;
}
inline std::string Update(const std::string& original,
                          const std::vector<std::pair<std::string, std::string>>& changes)
{
    auto lines = Lines(original);
    std::vector<bool> found(changes.size());
    std::string section;
    size_t networkEnd = std::string::npos;
    for (size_t index = 0; index < lines.size(); ++index)
    {
        auto& line = lines[index];
        auto text = line;
        if (text.compare(0, 3, "\xEF\xBB\xBF") == 0) text.erase(0, 3);
        const auto comment = text.find_first_of(";#");
        text = detail::Trim(text.substr(0, comment));
        if (text.empty()) continue;
        if (text.front() == '[')
        {
            if (section == "network") networkEnd = index;
            section = detail::Lower(detail::Trim(text.substr(1, text.find(']') - 1)));
            if (section == "network") networkEnd = lines.size();
            continue;
        }
        const auto equal = text.find('=');
        if (section != "network" || equal == std::string::npos) continue;
        for (size_t i = 0; i < changes.size(); ++i)
        {
            if (Key(text.substr(0, equal)) != Key(changes[i].first)) continue;
            found[i] = true;
            if (detail::Trim(text.substr(equal + 1)) == changes[i].second) continue;
            const auto realEqual = line.find('=');
            const auto realComment = line.find_first_of(";#", realEqual + 1);
            line = line.substr(0, realEqual + 1) + " " + changes[i].second +
                   (realComment == std::string::npos ? "" : " " + line.substr(realComment));
        }
    }
    // Preserve each original line terminator, including mixed LF/CRLF files.
    std::vector<std::string> endings;
    size_t start = 0;
    while (start < original.size())
    {
        const auto end = original.find('\n', start);
        endings.push_back(end == std::string::npos ? "" :
                          end > start && original[end - 1] == '\r' ? "\r\n" : "\n");
        if (end == std::string::npos) break;
        start = end + 1;
    }
    const std::string newline = original.find("\r\n") != std::string::npos ? "\r\n" : "\n";
    std::string result;
    const bool missing = std::find(found.begin(), found.end(), false) != found.end();
    const size_t insertion = networkEnd == std::string::npos ? lines.size() : networkEnd;
    for (size_t i = 0; i <= lines.size(); ++i)
    {
        if (missing && i == insertion)
        {
            if (!result.empty() && result.back() != '\n') result += newline;
            if (networkEnd == std::string::npos)
            {
                if (!result.empty() && !lines.back().empty()) result += newline;
                result += "[Network]" + newline;
            }
            for (size_t key = 0; key < changes.size(); ++key)
                if (!found[key]) result += changes[key].first + " = " + changes[key].second + newline;
            if (i == lines.size() && !original.empty() && original.back() != '\n')
                result.resize(result.size() - newline.size());
        }
        if (i < lines.size()) result += lines[i] + endings[i];
    }
    return result;
}
} // namespace lemmy::document

namespace lemmy::store {
struct Ops
{
    virtual ~Ops() = default;
    virtual bool Lock() = 0;
    virtual void Unlock() = 0;
    virtual bool Read(std::string& text, bool& missing) = 0;
    virtual bool Stage(const std::string& text) = 0;
    virtual bool Publish() = 0;
    virtual void Discard() = 0;
};
inline bool Commit(Ops& ops, const std::vector<std::pair<std::string, std::string>>& changes,
                   std::string* committed = nullptr)
{
    if (changes.empty()) return true;
    if (!ops.Lock()) return false;
    struct Unlock { Ops& ops; ~Unlock() { ops.Unlock(); } } unlock { ops };
    std::string original;
    bool missing = false;
    if (!ops.Read(original, missing) || original.find('\0') != std::string::npos) return false;
    const auto updated = document::Update(original, changes);
    if (!missing && updated == original) { if (committed) *committed=updated; return true; }
    if (!ops.Stage(updated)) { ops.Discard(); return false; }
    if (!ops.Publish()) { ops.Discard(); return false; }
    if (committed) *committed=updated;
    return true;
}
} // namespace lemmy::store
