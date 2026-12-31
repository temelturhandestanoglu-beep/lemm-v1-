import unittest
import tempfile
from pathlib import Path
import subprocess as sp
import bounded

class Logger(unittest.TestCase):
    def test_append_and_drain(self):
        with tempfile.TemporaryDirectory(dir=bounded.g.WORK) as d:
            root=Path(d)
            exe=root/'blocks'
            code=r'''
#include "blocks.h"
#include <thread>
struct Row { long i; char pad[88]; };
int main(){
    auto write=[](std::ostream& o,const Row& row){o<<row.i<<"\n";};
    lnr::Blocks<Row,decltype(write)> log("rows","frame\n",write);
    if(log.payload()!=393216)return 1;
    Row x{};
    for(long i=0;i<74640;++i){
        x.i=i;
        log.add(x);
        if(i%2048==2047)std::this_thread::sleep_for(std::chrono::milliseconds(35));
    }
    log.finish();
}'''
            sp.run(['g++','-std=c++17','-pthread','-O2','-x','c++','-Igame','-','-o',exe],
                      input=code,text=True,check=True)
            sp.run([exe],cwd=d,check=True)
            seq=(root/'rows').read_text().splitlines()
            self.assertEqual(seq[0],'frame')
            self.assertEqual(list(map(int,seq[1:])),list(range(74640)))
    def test_instrument(self):
        self.assertIn('route==4&&!timing',bounded.variant())
