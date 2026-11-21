"""Compile the production view model and execute the actual persisted menu order."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = (root / 'OptiScaler/menu/menu_common.cpp').read_text()
def main():
    with tempfile.TemporaryDirectory() as tmp:
        def run(path, name):
            binary = Path(tmp) / name
            subprocess.run(['g++','-std=c++20','-pthread','-I',str(root),str(path),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True)
        run(root / 'tests/runtime_status22.cpp', 'status')
        start=src.index('static constexpr const char* kTabShort')
        end=src.index('// Width of the side bar:',start)
        tab=Path(tmp)/'tab.cpp'
        tab.write_text('#include <algorithm>\n#include <array>\n#include <vector>\n#include <optional>\n#include <string>\n#include <cassert>\n#include <strings.h>\n#define _stricmp strcasecmp\n'+src[start:end]+'''
int main(){
    ReadTabOrder("ADV,FG,UP,NR,IMG,UI");
    assert(TabOrderString()=="ADV,FG,UP,NR,IMG,UI,Durum");
    ReadTabOrder("Durum,FG,FG,garbage,NR,ADV");
    assert(TabOrderString()=="Durum,FG,NR,ADV,UP,IMG,UI");
    assert(std::string(kTabName[6])=="Durum");
}''')
        run(tab, 'order')
        menu=src.split('void MenuCommon::RenderMainMenuTabs',1)[1].split('void MenuCommon::PlotLines',1)[0]
        assert 'case 6:' in menu and 'DrawRuntimeStatus' in menu.split('case 6:',1)[1].split('break;',1)[0]
        print('PASS existing tab ordering and Turkish status entry point')
if __name__=='__main__':
    main()
