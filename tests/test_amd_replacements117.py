"""Exercise the production menu filter with the real configuration option and provider IDs."""
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'OptiScaler'
config = (root / 'Config.h').read_text()
state = (root / 'State.h').read_text()
menu = (root / 'menu/menu_common.cpp').read_text()
enum = state[state.index('enum class FGNvngxReplacement'):].split('};', 1)[0] + '};'
option = config[config.index('enum HasDefaultValue'):config.index('constexpr inline int UnboundKey')]
filter_body = menu[menu.index('    const bool realAmd = primaryGpu.vendorId', menu.index('nvngxOptions.clear()')):
                   menu.index('    // Folder names in FGNvngxReplacement')]
source = '''
#include <array>
#include <cassert>
#include <concepts>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>
''' + enum + option + '''
using Provider = FGNvngxReplacement;
enum class VendorId { AMD, Nvidia, Intel };
struct Gpu { VendorId vendorId; };
struct Config { CustomOptional<Provider> FGNvngxReplacement{Provider::Nukems}; };
struct Row { Provider value; bool hidden; };
using Rows = std::array<Row, 7>;
void render(Gpu primaryGpu, Config* config, Rows& nvngxOptions) {
''' + filter_body + '''
}
int main() {
    for (auto vendor : {VendorId::AMD, VendorId::Nvidia, VendorId::Intel}) {
        for (int selected = -1; selected <= 6; ++selected) {
            Config config;
            if (selected >= 0) config.FGNvngxReplacement.set_from_config(Provider(selected));
            const auto running = config.FGNvngxReplacement.value_or_default();
            for (int draw = 0; draw < 3; ++draw) {
                Rows rows{};
                for (int i = 0; i < 7; ++i)
                    rows[i] = {Provider(i == 5 ? 100 : i), i == 1 || i == 2 || i == 4};
                const auto before = rows;
                render({vendor}, &config, rows);
                for (int i = 0; i < 7; ++i) {
                    const bool expected = vendor == VendorId::AMD && i <= 4 ? i != selected : before[i].hidden;
                    assert(rows[i].hidden == expected && rows[i].value == before[i].value);
                }
                assert(config.FGNvngxReplacement.value_or_default() == running);
            }
        }
    }
}
'''
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'menu'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-x', 'c++',
                    '-', '-o', str(exe)], input=source, text=True, check=True)
    subprocess.run([exe], check=True)
print('PASS 24 vendor/selection combinations across three menu draws')
