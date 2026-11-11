#pragma once
#include <optional>
#include <string>
struct Config {
 std::optional<std::string> NrBackend;
 static Config* Instance(){static Config c;return &c;}
};
