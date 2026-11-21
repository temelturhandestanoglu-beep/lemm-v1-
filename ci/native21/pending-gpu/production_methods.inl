bool WaitForPost(DWORD ms = 4000)
    {
        if(postSubmissionUnconfirmed)return false;
        if(!postFence)return true;
        auto completed=postFence->GetCompletedValue();
        if(completed==UINT64_MAX)return false;
        if(completed<postSerial){
            if(!ms)return false;
            HANDLE done=CreateEventW(nullptr,FALSE,FALSE,nullptr);
            if(!done)return false;
            const bool signaled=SUCCEEDED(postFence->SetEventOnCompletion(postSerial,done)) &&
                                WaitForSingleObject(done,ms)==WAIT_OBJECT_0;
            CloseHandle(done);
            completed=postFence->GetCompletedValue();
            if(!signaled || completed==UINT64_MAX || completed<postSerial)return false;
        }
        postFrame.Reset();postTarget.Reset();postMotion.Reset();postDepth.Reset();
        return true;
    }

bool WaitForFrame(DWORD ms = 4000)
    {
        // The main fence precedes PostUpscale. It never proves completion of that later submission.
        if(!WaitForPost(ms))return false;
        if (frameSubmissionUnconfirmed)
            return false;
        const auto completed = fence->GetCompletedValue();
        Lemmylevni::FrameProvenance::Published.Completed(reinterpret_cast<std::uintptr_t>(this), completed, GetTickCount64());
        if (completed == UINT64_MAX)
            return false;
        if (completed >= serial)
            return true;
        if(ms==0)return false; // Nonblocking admission never creates an event or resets live lists.
        HANDLE done = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (!done)
            return false;
        const bool signaled =
            SUCCEEDED(fence->SetEventOnCompletion(serial, done)) && WaitForSingleObject(done, ms) == WAIT_OBJECT_0;
        CloseHandle(done);
        // An event wake alone is not proof that this frame finished on a live device.
        const auto finished = fence->GetCompletedValue();
        Lemmylevni::FrameProvenance::Published.Completed(reinterpret_cast<std::uintptr_t>(this), finished, GetTickCount64());
        return signaled && finished != UINT64_MAX && finished >= serial;
    }

void TimedOut(const char* what)
    {
        if (frameSubmissionUnconfirmed || postSubmissionUnconfirmed)
        {
            stopped = true;
            timedOut = false;
            status = "NR without upscaling: queue submission was not confirmed; NR is off and resources are retained";
            return;
        }
        // A context a failure stopped stays stopped: a timeout after it must not make it resumable.
        if (stopped && !timedOut)
            return;
        stopped = true;
        timedOut = fence->GetCompletedValue() != UINT64_MAX &&
                   (!postFence || postFence->GetCompletedValue() != UINT64_MAX);
        status = timedOut ? std::string("NR without upscaling: GPU timeout ") + what +
                                "; NR goes on once that frame finishes"
                          : std::string("NR without upscaling: the D3D12 device was removed; NR is off");
        LOG_WARN("{}", status);
    }

bool Resume()
    {
        if (!WaitForPost(0))return false;
        if (frameSubmissionUnconfirmed)
            return false;
        if (!stopped)
            return true;
        const auto completed = fence->GetCompletedValue();
        if (!timedOut || completed == UINT64_MAX || completed < serial)
            return false;
        heldBack.Reset();
        stopped = timedOut = false;
        // A resize that came while the frame was out still has to drop the old size, or every frame after it waits
        // for a swapchain reset that already happened.
        if (resizeMissed)
            ResetSize();
        status = "NR without upscaling: the frame that timed out finished; NR goes on";
        LOG_WARN("{}", status);
        return true;
    }

void ReleaseBackBuffer(DWORD ms = 4000)
    {
        const bool done = WaitForFrame(ms);
        if (!done)
            TimedOut("on NR's frame; the backbuffer is kept until it finishes");
        // A permanent live-queue failure is not completion. On device removal
        // release only the game's buffer; pass/runtime leases stay retained.
        if (done || fence->GetCompletedValue() == UINT64_MAX)
            heldBack.Reset();
    }
