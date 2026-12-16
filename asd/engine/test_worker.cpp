#include "worker.h"
#include "first.h"
#include <cassert>
#include <cstdio>
#include <functional>
#include <memory>
#include <stdexcept>

using Task = std::function<void()>;
using Service = EngineLab::Worker<Task>;
int main() {
    unsigned completed=0;
    Task job;
    {
        Service worker;
        std::thread::id id;
        for (unsigned i=0;i<10000;++i) {
            job = [&,i] {
                assert(completed==i);
                if (!i) id=std::this_thread::get_id();
                assert(id==std::this_thread::get_id() && id!=std::thread::id{});
                ++completed;
            };
            assert(worker.post(job));
            assert(!worker.post(job)); // never queue or overwrite an unretired task
            worker.finish();
        }
        job=[] { throw std::runtime_error("intentional"); };
        assert(worker.post(job));
        bool caught=false;
        try { worker.finish(); } catch (const std::runtime_error&) { caught=true; }
        assert(caught);
        // Force a race and prove that a late object does not escape to the next task.
        EngineLab::First<std::shared_ptr<unsigned>,1> pending;
        std::binary_semaphore entered{0}, resume{0};
        job=[&] {
            auto published=pending.prepare(0,[&](unsigned) {
                entered.release();
                resume.acquire();
                return std::make_shared<unsigned>(37);
            });
            assert(!published);
        };
        assert(worker.post(job));
        entered.acquire();
        pending.close();
        assert(!pending.take(0));
        resume.release();
        worker.finish();
        assert(!pending.take(0));
        job=[&] { ++completed; };
        assert(worker.post(job)); // destruction retires pending work before shutdown
    }
    assert(completed==10001);
    for (int i=0;i<50;++i) { Service empty; }
    std::puts("WORKER CPU PASS transitions=10000 late=1 recovered=1 drained=1");
}
