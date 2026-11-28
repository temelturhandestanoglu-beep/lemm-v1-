#pragma once
// Included in the custom host's private namespace, after its image/key types.
// The public LmxxfNr ABI stays unchanged; nr::Runtime is the 0.1.0 network only.
struct ProductRuntime : nr::Runtime
{
    std::unique_ptr<nr::renodx::Stage> reno;
    uint32_t renoPasses = 0;
    Image exposure, first;
    bool firstWritten = false;
    VkDevice device{};
    NetworkKey key;
    nr::HostDevice host;
    nr::RuntimeConfig networkConfig;
    nrvk::Context composition;
    std::unique_ptr<nr::wilsjo2::Stage> w2;
    std::unique_ptr<mochi110::Fast> fast;
    std::unique_ptr<mochi110::Passes> stack;
    nr::wilsjo2::FlowState flow;
    nrvk::Context::Image networkInput{}, networkOutput{};
    std::set<uint64_t> warmedFeatures;
    nr::gpu::Uses compositionUses;
    struct Meter { nrvk::Buffer buffer; nr::gpu::Ticket gpu; float bias = 0; bool submitted = false; uint64_t serial = 0; };
    std::array<Meter, 4> meters;
    float meterEv = NAN;
    uint64_t meterSerial = 0, meterObserved = 0;
    struct Surface {
        nrvk::Context::Image image;
        nr::ColourFrame frame;
        bool owned = false;
    };
    struct Retired { std::unique_ptr<Surface> surface; nr::gpu::Uses uses; };
    std::vector<Retired> retired;
    std::vector<std::unique_ptr<Surface>> surfaces;

    ProductRuntime(const nr::HostDevice& h, const nr::RuntimeConfig& config, const nr::TemporalConfig& temporal,
                   const NetworkKey& k, Vulkan& vk)
        : nr::Runtime(h, config, nr::ControlMaskConfig{}, temporal), device(h.device), key(k), host(h), networkConfig(config)
    {
        composition.set_arch(h.arch);
        composition.instance = h.instance; composition.physical = h.physical; composition.device = h.device;
        composition.queue = h.queue; composition.family = h.queue_family; composition.adopted = true;
        composition.queue_lock = h.queue_lock; composition.queue_unlock = h.queue_unlock;
        composition.pipeline_robustness = h.pipeline_robustness;
        vkGetPhysicalDeviceMemoryProperties(h.physical, &composition.mem);
        try {
            networkInput = composition.image(config.width, config.height, config.colour_format, true);
            networkOutput = composition.image(config.width, config.height, config.colour_format, true);
            composition.transition(networkInput, VK_IMAGE_LAYOUT_GENERAL);
            composition.transition(networkOutput, VK_IMAGE_LAYOUT_GENERAL);
            if (key.renodx) {
                nr::renodx::StageConfig sc;
                sc.shaders = config.root + "/dlssnr-amd/shaders/renodx";
                sc.width = key.width; sc.height = key.height;
                sc.nr_width = key.renoWidth; sc.nr_height = key.renoHeight;
                sc.frame_format = key.format; sc.hdr_flag = key.linear;
                sc.settings.source_encoding = key.sourceEncoding; sc.settings.linear_unit_nits = key.linearNits;
                if (key.firstPass) sc.first_format = VK_FORMAT_R32G32B32A32_SFLOAT;
                reno = std::make_unique<nr::renodx::Stage>(h, sc);
                reno->prepare_interleaved(key.renoInterleavedPasses, key.renoInterleavedPreset);
                fast = std::make_unique<mochi110::Fast>(composition, config.root + "/dlssnr-amd/shaders/runtime",
                                                      config.width, config.height);
            } else {
                w2 = std::make_unique<nr::wilsjo2::Stage>(h, config.root + "/dlssnr-amd/shaders/wilsjo2");
                if (key.maxPasses > 1)
                    stack = std::make_unique<mochi110::Passes>(composition,
                        config.root + "/dlssnr-amd/legacy104/shaders/runtime", config.width, config.height,
                        key.maxPasses, key.cascade);
            }
            exposure.Create(vk, VK_FORMAT_R32_SFLOAT, 1, 1);
            for (auto& meter : meters) meter.buffer = composition.buffer(16, true);
            if (key.firstPass && (!reno || reno->exports_first()))
                first.Create(vk, VK_FORMAT_R32G32B32A32_SFLOAT, key.width, key.height);
        } catch (...) { ReleaseComposition(); throw; }
    }
    ~ProductRuntime() { ReleaseComposition(); }
    void ReleaseComposition() {
        // Session's owned fences prove every use complete before this runs.
        fast.reset(); stack.reset(); w2.reset(); reno.reset();
        for (auto& s : surfaces) composition.destroy(s->image);
        for (auto& r : retired) composition.destroy(r.surface->image);
        surfaces.clear(); retired.clear();
        composition.destroy(networkInput); composition.destroy(networkOutput);
        for (auto& meter : meters) composition.destroy(meter.buffer);
        exposure.Release(device); first.Release(device);
        composition.destroy();
    }
    void release_feature(uint64_t feature) { warmedFeatures.erase(feature); nr::Runtime::release_feature(feature); }
    void drop_history() { warmedFeatures.clear(); flow.latch = true; nr::Runtime::drop_history(); }
    void forget_history() { warmedFeatures.clear(); flow.latch = true; nr::Runtime::forget_history(); }
    void SubmittedComposition(const nr::gpu::Ticket& ticket) {
        for (auto& meter : meters) if (meter.gpu == ticket) meter.submitted = true;
    }
    float RecordMeter(VkCommandBuffer cmd, const nr::Preprocess& prep) {
        for (auto& meter : meters) if (meter.gpu && meter.gpu->strict_ready()) {
            if (meter.submitted && meter.serial > meterObserved) {
                const auto* value = static_cast<const float*>(meter.buffer.mapped);
                if (value[1] > .5f && std::isfinite(value[0])) {
                    meterEv = value[0] + meter.bias;
                    meterObserved = meter.serial;
                }
            }
            meter.gpu.reset(); meter.submitted = false;
        }
        if (!prep.active() || prep.exposure != 1) { meterEv = NAN; return meterEv; }
        const auto ticket = nr::gpu::current();
        if (!ticket) return meterEv;
        for (auto& meter : meters) if (!meter.gpu) {
            bool copied = false;
            if (reno) copied = reno->copy_preprocess_meter(cmd, meter.buffer.handle);
            else if (flow.p_state) {
                const auto& state = static_cast<Surface*>(flow.p_state.h)->frame;
                mochi110::barrier(cmd);
                VkBufferImageCopy region{};
                region.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
                region.imageExtent = {1, 1, 1};
                vkCmdCopyImageToBuffer(cmd, state.image, VK_IMAGE_LAYOUT_GENERAL, meter.buffer.handle, 1, &region);
                copied = true;
            }
            if (copied) {
                VkMemoryBarrier after{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
                after.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT; after.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
                vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                                     0, 1, &after, 0, nullptr, 0, nullptr);
                meter.gpu = ticket; meter.bias = prep.bias_ev; meter.serial = ++meterSerial;
            }
            break; // all four slots retained: skip the diagnostic copy, never reuse an in-flight buffer
        }
        return meterEv;
    }
    bool fast_available(const nr::ColourFrame& f, const nr::Controls& c, uint32_t method) const {
        return !stale() && fast && fast->available(method) && c.enabled && c.apply_model &&
               c.passes == 1 && !c.preprocess.active() && f.format == networkConfig.colour_format &&
               f.width == networkConfig.width && f.height == networkConfig.height &&
               (f.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT);
    }
    nr::EngineResult RecordNetwork(VkCommandBuffer cmd, nr::EngineFrame e, nr::Controls c,
                                   const nr::lemmy_fast::FramePlan& plan, int warmup, uint32_t pass) {
        compositionUses.touch();
        if (!plan.valid_for(static_cast<nr::Runtime*>(this), fast_available(e.colour, c, plan.requested.method)))
            throw std::logic_error("Fast admission no longer matches the selected runtime");
        const nr::ColourFrame source = e.colour, target = e.target.image ? e.target : e.colour;
        const bool convert = source.format != networkConfig.colour_format || target.format != networkConfig.colour_format;
        if (source.width != networkConfig.width || source.height != networkConfig.height ||
            target.width != source.width || target.height != source.height)
            throw std::logic_error("composition and network extents differ");
        // The private pair also makes non-temporal input immutable across calls.
        const bool private_pair = convert || !e.motion.image || source.image == target.image;
        if (private_pair) {
            mochi110::copy(cmd, source, mochi110::frame(networkInput));
            e.colour = mochi110::frame(networkInput); e.target = mochi110::frame(networkOutput);
        }
        c.passes = 1; c.per_pass.clear(); c.preprocess = {};
        c.feature = e.feature;
        const bool cold = e.reset || !warmedFeatures.count(e.feature);
        const int repeats = e.motion.image && cold && c.enabled && c.apply_model ? std::clamp(warmup, 0, 8) : 0;
        nr::EngineResult result{};
        const float history = c.history_strength;
        for (int i = 0; i <= repeats; ++i) {
            nr::EngineFrame run = e;
            nr::Controls controls = c;
            if (i) {
                run.reset = false;
                run.history = {}; // repeats consume this frame's preceding model result
                run.motion_scale_x = run.motion_scale_y = 0.f;
                controls.history_strength = i == repeats && repeats > 1 ? history : .5f;
            }
            nr::EngineResult r{};
            if (run.motion.image) r = nr::Runtime::record_engine(cmd, run, controls);
            else {
                mochi110::copy(cmd, run.colour, run.target);
                r.frame = nr::Runtime::record(cmd, run.target, controls, run.reset);
                r.motion_provider = "none";
            }
            result.frame.network_dispatches += r.frame.network_dispatches;
            result.frame.applied = r.frame.applied;
            result.frame.effective_skin = r.frame.effective_skin;
            result.frame.effective_background = r.frame.effective_background;
            if (!i) result.history_consumed = r.history_consumed;
        }
        if (result.frame.applied && e.motion.image) warmedFeatures.insert(e.feature);
        bool applied = false;
        if (fast && result.frame.applied)
            applied = fast->record(cmd, e.colour, e.target, plan.recording_settings(), pass != 0);
        plan.note_recorded(applied);
        if (private_pair) mochi110::copy(cmd, e.target, target);
        return result;
    }

    class FlowIo final : public nr::wilsjo2::FlowIo {
        ProductRuntime& r_;
        VkCommandBuffer cmd_;
        const nr::EngineFrame& frame_;
        const Job& job_;
        uint32_t& calls_, &passes_;
        bool& consumed_, &reset_;
    public:
        FlowIo(ProductRuntime& r, VkCommandBuffer cmd, const nr::EngineFrame& frame, const Job& job,
               uint32_t& calls, uint32_t& passes, bool& consumed, bool& reset)
            : r_(r), cmd_(cmd), frame_(frame), job_(job), calls_(calls), passes_(passes), consumed_(consumed), reset_(reset) {}
        static nr::wilsjo2::Image image_of(nr::wilsjo2::Surf s) {
            if (!s) return {};
            const auto& f = static_cast<Surface*>(s.h)->frame;
            return {f.image, f.format, f.width, f.height, VK_IMAGE_LAYOUT_GENERAL};
        }
        nr::wilsjo2::Surf make(nr::wilsjo2::Fmt fmt, uint32_t w, uint32_t h, bool) override {
            using F = nr::wilsjo2::Fmt;
            const VkFormat format = fmt == F::kFrame ? r_.networkConfig.colour_format : fmt == F::kHalf ? VK_FORMAT_R16G16B16A16_SFLOAT :
                fmt == F::kF32 ? VK_FORMAT_R32G32B32A32_SFLOAT : fmt == F::kR32F ? VK_FORMAT_R32_SFLOAT :
                fmt == F::kRG32F ? VK_FORMAT_R32G32_SFLOAT : fmt == F::kRG16F ? VK_FORMAT_R16G16_SFLOAT : VK_FORMAT_R16_SFLOAT;
            // Surface has plain GPU handles: finish vector allocation before acquiring them.
            r_.surfaces.reserve(r_.surfaces.size() + 1);
            auto s = std::make_unique<Surface>();
            try {
                s->image = r_.composition.image(w, h, format, true);
                s->owned = true; s->frame = mochi110::frame(s->image);
                ImageBarrier(cmd_, s->frame.image, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL,
                             VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, 0, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                             VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT);
                s->image.layout = VK_IMAGE_LAYOUT_GENERAL;
            } catch (...) { r_.composition.destroy(s->image); throw; }
            const nr::wilsjo2::Surf result{s.get()};
            r_.surfaces.push_back(std::move(s));
            return result;
        }
        void retire(nr::wilsjo2::Surf& s) override {
            if (!s) return;
            for (auto i = r_.surfaces.begin(); i != r_.surfaces.end(); ++i) if (i->get() == s.h) {
                // Both steps can allocate; keep the active owner intact until they succeed.
                auto uses = r_.compositionUses;
                r_.retired.reserve(r_.retired.size() + 1);
                r_.retired.push_back({std::move(*i), std::move(uses)}); r_.surfaces.erase(i); break;
            }
            s = {};
        }
        void use(nr::wilsjo2::Surf, nr::wilsjo2::Access) override {}
        bool record(const Recorder& fn) override { return fn(cmd_, *r_.w2, image_of); }
        bool has(nr::wilsjo2::Mode mode) const override { return r_.w2->has(mode); }
        bool has_fast() const override { return r_.w2->has_fast(); }
        bool has_il() const override { return r_.w2->has_il(); }
        bool stage_failed() const override { return false; }
        bool style_graded() const override { return r_.style_grade_active(); }
        bool style_grade_accelerated() const override { return r_.style_grade_accelerated(); }
        nr::wilsjo2::PassReady pass(uint32_t k, const nr::wilsjo2::PassControls&, uint32_t w, uint32_t h) override {
            return k < r_.key.maxPasses && w == r_.networkConfig.width && h == r_.networkConfig.height ?
                   nr::wilsjo2::PassReady::kReady : nr::wilsjo2::PassReady::kFailed;
        }
        void release_passes(size_t from) override {
            for (size_t k = from; k < r_.flow.built.size(); ++k) r_.release_feature(k + 1);
        }
        int network(const nr::wilsjo2::NetCall& call) override {
            const auto colour = [](nr::wilsjo2::Surf s) { return s ? static_cast<Surface*>(s.h)->frame : nr::ColourFrame{}; };
            nr::EngineFrame e = frame_;
            e.colour = colour(call.input); e.target = colour(call.output);
            e.motion = colour(call.motion); e.depth = colour(call.depth); e.history = colour(call.history);
            e.depth_inverted = call.depth_inverted; e.feature = call.pass + 1; e.reset = call.reset;
            e.depth_x = call.depth_rect.x; e.depth_y = call.depth_rect.y;
            e.motion_x = call.motion_rect.x; e.motion_y = call.motion_rect.y;
            nr::Controls c = job_.controls;
            c.intensity = call.controls.intensity; c.style = int(call.controls.style);
            c.local_tone = call.controls.local_tone; c.local_structure = call.controls.local_structure;
            c.skin_structure = call.controls.skin_structure; c.automatic_mask = call.controls.auto_mask;
            c.seed_fixed = !call.noise_every_frame; c.model_capture_allowed = call.last;
            c.passes = 1; c.preprocess = {}; c.per_pass.clear();
            c.apply_model = true; // the custom host restores the original after a requested no-effect evaluation
            if (!call.last) c.intensity = std::min(c.intensity, 1.f);
            if (r_.key.cascade && call.pass > 0 &&
                (call.pass > job_.controls.per_pass.size() || !job_.controls.per_pass[call.pass - 1].used))
                c.local_tone = job_.controls.local_tone;
            reset_ |= call.reset;
            const bool grade = job_.styleGrade;
            if (call.raw) { c.intensity = 1.f; r_.set_style_grade(false); }
            struct Restore { ProductRuntime& r; bool grade; ~Restore() { r.set_style_grade(grade); } } restore{r_, grade};
            if (r_.stack && call.pass == 2 && job_.controls.passes == 3 && job_.controls.pass3_estimate) {
                r_.stack->estimate(cmd_, e.target, job_.controls.anti_halo, job_.controls.anti_halo_margin);
                return 0; // two actual model calls; this estimate does not invent a third history or dispatch count
            }
            if (r_.stack) e.colour = r_.stack->input(cmd_, call.pass, e.colour, r_.key.cascade);
            const auto result = r_.RecordNetwork(cmd_, e, c, job_.fastPlan, job_.warmup, call.pass);
            if (r_.stack && result.frame.applied)
                r_.stack->captured(cmd_, call.pass, e.target, call.last, job_.controls.anti_halo,
                                  job_.controls.anti_halo_margin);
            calls_ += result.frame.network_dispatches; passes_ += result.frame.applied;
            consumed_ |= result.history_consumed;
            return result.frame.applied ? 0 : -1;
        }
        void finish() override { r_.w2->end_recording(); }
        void say(const char* text) override { nr::logf("[mochi110] %s", text); }
    };
    bool RecordWilsjo2(VkCommandBuffer cmd, const nr::EngineFrame& frame, const Job& job,
                       uint32_t& calls, uint32_t& passes, bool& actualReset) {
        compositionUses.touch(); firstWritten = false;
        for (auto i = retired.begin(); i != retired.end();) {
            if (i->uses.ready()) { composition.destroy(i->surface->image); i = retired.erase(i); } else ++i;
        }
        nr::wilsjo2::Settings s;
        const auto& c = job.controls;
        s.run_before_sr = true; s.passes = uint32_t(c.passes); s.unlock_passes = true;
        s.style = uint32_t(c.style); s.intensity = c.intensity; s.local_tone = c.local_tone;
        s.local_structure = c.local_structure; s.skin_structure = c.skin_structure; s.auto_mask = c.automatic_mask;
        s.history_strength = job.history; s.pre_history = c.pre_history;
        s.noise_every_frame = !c.seed_fixed && (frame.motion.image || c.noise_every_frame);
        s.working_scale = key.scale; s.white_point_source = 0; s.white_point_scale = job.white;
        s.colour_limit = false; // preserve the custom host's pre-0.1.0 resolve
        s.transfer_strength = c.detail_strength; s.colour_strength = c.colour_strength; s.max_ratio = c.max_ratio;
        s.transfer = uint32_t(nr::kEnlargeToIni[std::clamp(c.transfer, 0, 4)]); s.classic_scaler = uint32_t(c.classic_scaler);
        s.debug_view = c.debug_view; s.show_skin_mask = c.show_skin_mask;
        s.skin_protection = c.skin_protection; s.skin_detail = c.skin_detail; s.skin_colour = c.skin_colour;
        s.environment_detail = c.environment_detail; s.environment_colour = c.environment_colour;
        s.reversible_mode = uint32_t(c.reversible_mode); s.replace_detail_strength = c.replace_detail;
        s.scaling_downscaler = uint32_t(c.scaling_downscaler);
        for (size_t k = 0; k < c.per_pass.size() && k + 1 < nr::wilsjo2::kMaxPasses; ++k) if (c.per_pass[k].used) {
            const auto& p = c.per_pass[k]; auto& q = s.pass[k + 1];
            q.has_style = q.has_intensity = q.has_local_structure = q.has_local_tone = q.has_skin_structure = q.has_auto_mask = true;
            q.style = uint32_t(p.style); q.intensity = p.intensity; q.local_structure = p.local_structure;
            q.local_tone = p.local_tone; q.skin_structure = p.skin_structure; q.auto_mask = p.automatic_mask;
        }
        Surface target{{}, frame.colour}, motion{{}, frame.motion}, depth{{}, frame.depth}, firstSurface;
        nr::wilsjo2::FlowFrame f;
        f.target = {&target}; f.width = frame.colour.width; f.height = frame.colour.height;
        f.direct_ok = true; f.unorm = !IsLinear(frame.colour.format); f.hdr = key.linear;
        f.reset = frame.reset; f.preprocess = c.preprocess; f.before_upscale = true;
        if (frame.motion.image) { f.motion = {&motion}; f.motion_rect = {0, 0, frame.motion.width, frame.motion.height}; }
        if (frame.depth.image) { f.depth = {&depth}; f.depth_rect = {0, 0, frame.depth.width, frame.depth.height}; }
        if (frame.depth_inverted) f.flags |= 1u << 3;
        f.mv_x = frame.motion_scale_x * float(frame.motion.width); f.mv_y = frame.motion_scale_y * float(frame.motion.height);
        if (job.firstPass && c.apply_model && first.image) {
            firstSurface.frame = frame.colour; firstSurface.frame.image = first.image;
            firstSurface.frame.format = VK_FORMAT_R32G32B32A32_SFLOAT;
            ImageBarrier(cmd, first.image, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL,
                         VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT,
                         VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT);
            f.first_target = {&firstSurface}; f.first_written = &firstWritten;
        }
        if (!c.enabled) { job.fastPlan.note_recorded(false); return false; }
        bool consumed = false;
        FlowIo io(*this, cmd, frame, job, calls, passes, consumed, actualReset);
        if (!nr::wilsjo2::flow_run(io, flow, f, s, uint64_t(key.format)))
            throw std::runtime_error("wilsjo2 composition could not record the requested frame");
        return consumed;
    }
};
