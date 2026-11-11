"""Exercise the actual Logger.cpp cached-file-sink setup against a blocked real spdlog sink."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
s=(root/'OptiScaler/Logger.cpp').read_text()
a=s.index('                auto& cached=lifetime.files[logPath];');b=s.index('                sinks.push_back(file_sink);',a)
block=s[a:b]
code=r'''
#include <spdlog/async.h>
#include <spdlog/sinks/base_sink.h>
#include <spdlog/sinks/basic_file_sink.h>
#include <condition_variable>
#include <future>
#include <map>
#include <cstdio>
struct Blocked : spdlog::sinks::base_sink<std::mutex> {
 std::mutex gate;std::condition_variable cv;bool entered=false,released=false;
 void sink_it_(const spdlog::details::log_msg&) override {
  std::unique_lock<std::mutex> l(gate);entered=true;cv.notify_all();cv.wait(l,[&]{return released;});}
 void flush_()override{}
};
struct Lifetime {std::map<std::string,spdlog::sink_ptr> files;};
spdlog::sink_ptr Configure(Lifetime& lifetime,const std::string& logPath){BLOCK return file_sink;}
int main(){
 auto sink=std::make_shared<Blocked>();Lifetime lifetime;lifetime.files["existing"]=sink;
 auto pool=std::make_shared<spdlog::details::thread_pool>(8,1);
 auto log=std::make_shared<spdlog::async_logger>("probe",sink,pool,spdlog::async_overflow_policy::overrun_oldest);
 log->info("blocked disk write");
 {std::unique_lock<std::mutex> l(sink->gate);if(!sink->cv.wait_for(l,std::chrono::seconds(2),[&]{return sink->entered;}))return 2;}
 auto changed=std::async(std::launch::async,[&]{return Configure(lifetime,"existing");});
 const bool live=changed.wait_for(std::chrono::seconds(2))==std::future_status::ready;
 {std::lock_guard<std::mutex> l(sink->gate);sink->released=true;sink->cv.notify_all();}
 const bool same=changed.get()==sink;
 if(!live){std::fprintf(stderr,"FAIL: production cached sink reconfiguration waited on disk mutex\n");return 1;}
 if(!same)return 3;
 puts("PASS: production cached sink reconfiguration completes while disk worker remains blocked");
}
'''.replace('BLOCK',block)
with tempfile.TemporaryDirectory() as td:
 p=Path(td);(p/'test.cpp').write_text(code)
 subprocess.run(['g++','-std=c++20','-O2','-pthread','-I'+str(root/'external/spdlog/include'),str(p/'test.cpp'),'-o',str(p/'probe')],check=True)
 subprocess.run([str(p/'probe')],check=True)
