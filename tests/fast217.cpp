// Temporal regression fixture. Reuse the existing Vulkan setup, allocations and transitions.
// The actual RenoDX stage invokes a deterministic nonlinear surrogate, never trained NR weights.
#define main reno216_main
#include "reno_gpu216_vk.cpp"
#undef main
#include <array>
#include <cmath>
#include <fstream>

namespace
{
constexpr unsigned W = 128, H = 72, Length = 12;
constexpr const char* scenes[] = {"flat", "static", "object", "turn", "reveal", "cut"};
constexpr unsigned N = std::size(scenes) * Length;
using Image = std::vector<uint8_t>;
using Clip = std::vector<Image>;

// Descriptors and views for up to three invocations stay alive until the host readback completes.
struct Surrogate
{
    Gpu& gpu;
    VkDescriptorSetLayout layout {};
    VkDescriptorPool pool {};
    VkPipelineLayout pl {};
    VkPipeline pipeline {};
    std::vector<VkImageView> views;

    Surrogate(Gpu& g, const char* path) : gpu(g)
    {
        const auto dev = gpu.device;
        std::ifstream file(path, std::ios::binary | std::ios::ate);
        const auto bytes = file.tellg();
        require(bytes > 0 && (bytes % 4)==0, "Invalid surrogate shader");
        std::vector<uint32_t> code(size_t(bytes)/4);
        file.seekg(0);
        require(bool(file.read(reinterpret_cast<char*>(code.data()), bytes)), "Short SPIR-V read");
        VkShaderModuleCreateInfo sm { VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO };
        sm.codeSize = size_t(bytes);
        sm.pCode = code.data();
        VkShaderModule module {};
        VK_OK(vkCreateShaderModule(dev, &sm, nullptr, &module));
        VkDescriptorSetLayoutBinding bindings[2] {};
        for (unsigned i=0; i<2; ++i)
            bindings[i] = {i, VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
        VkDescriptorSetLayoutCreateInfo dl { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
        dl.bindingCount = 2;
        dl.pBindings = bindings;
        VK_OK(vkCreateDescriptorSetLayout(dev, &dl, nullptr, &layout));
        VkDescriptorPoolSize size {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 6};
        VkDescriptorPoolCreateInfo dp { VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO };
        dp.poolSizeCount = 1;
        dp.pPoolSizes = &size;
        dp.maxSets = 3;
        VK_OK(vkCreateDescriptorPool(dev, &dp, nullptr, &pool));
        VkPipelineLayoutCreateInfo li { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
        li.setLayoutCount = 1;
        li.pSetLayouts = &layout;
        VK_OK(vkCreatePipelineLayout(dev, &li, nullptr, &pl));
        VkComputePipelineCreateInfo pi { VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO };
        pi.layout = pl;
        pi.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
        pi.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
        pi.stage.module = module;
        pi.stage.pName = "main";
        VK_OK(vkCreateComputePipelines(dev,VK_NULL_HANDLE,1,&pi,nullptr,&pipeline));
        vkDestroyShaderModule(dev,module,nullptr);
    }

    void record(const nr::ColourFrame& p, const nr::ColourFrame& n)
    {
        require(p.image != n.image && p.width==W && n.width==W && p.height==H && n.height==H &&
                p.format==n.format && p.format==VK_FORMAT_R16G16B16A16_SFLOAT, "Unexpected network resources");
        VkDescriptorSetAllocateInfo ai {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        ai.descriptorPool = pool;
        ai.descriptorSetCount = 1;
        ai.pSetLayouts = &layout;
        VkDescriptorSet set {};
        VK_OK(vkAllocateDescriptorSets(gpu.device,&ai,&set));
        VkDescriptorImageInfo images[2] {};
        VkWriteDescriptorSet writes[2] {};
        for (unsigned i=0; i<2; ++i)
        {
            VkImageViewCreateInfo vi {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
            vi.image = i ? n.image : p.image;
            vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
            vi.format = p.format;
            vi.subresourceRange = range;
            VK_OK(vkCreateImageView(gpu.device,&vi,nullptr,&images[i].imageView));
            views.push_back(images[i].imageView);
            images[i].imageLayout = VK_IMAGE_LAYOUT_GENERAL;
            writes[i] = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            writes[i].dstSet = set;
            writes[i].dstBinding = i;
            writes[i].descriptorCount = 1;
            writes[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
            writes[i].pImageInfo = &images[i];
        }
        vkUpdateDescriptorSets(gpu.device,2,writes,0,nullptr);
        const auto cmd = gpu.cmd;
        const auto sync = [&] {
            VkMemoryBarrier b {VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            b.srcAccessMask = b.dstAccessMask = rw;
            vkCmdPipelineBarrier(cmd,all,all,0,1,&b,0,nullptr,0,nullptr);
        };
        sync();
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&set,0,nullptr);
        vkCmdDispatch(cmd,(W+7)/8,(H+7)/8,1);
        sync();
    }

    void clear()
    {
        for (auto view : views) vkDestroyImageView(gpu.device,view,nullptr);
        views.clear();
    }
    ~Surrogate()
    {
        clear();
        vkDestroyPipeline(gpu.device,pipeline,nullptr);
        vkDestroyPipelineLayout(gpu.device,pl,nullptr);
        vkDestroyDescriptorPool(gpu.device,pool,nullptr);
        vkDestroyDescriptorSetLayout(gpu.device,layout,nullptr);
    }
};

struct Mode
{
    const char* name;
    int method; // Negative numbers select that many real Legacy passes.
    unsigned preset = 2;
    bool vectors = true;
    bool intermittent = false;
    bool resetEveryFrame = false;
    bool depth = true;
    bool gainOnly = false;
    bool inverted = false;
    uint16_t badVector = 0;
    bool lines = false;
    bool trail = false;
    float strength = 2.f;
    bool reversing = false;
    bool hidePast = false;

    bool hasDepth(unsigned i) const
    {
        return depth && (!gainOnly || (i%Length!=5 && i%Length!=6));
    }

    bool hasMotion(unsigned i) const
    {
        const auto t = i % Length;
        // One, then two, then three absent frames. Exercise fresh history with retained images.
        return vectors && !(intermittent && (t == 2 || t == 5 || t == 6 || (t >= 8 && t <= 10)));
    }
};

int left(int scene, int t) { return scene==2 ? 10+5*t : 7+8*t; }
bool object(int scene,int t,int x,int y)
{
    return (scene==2 || scene==4) && y>=10 && y<62 && x>=left(scene,t) && x<left(scene,t)+28;
}
bool resetFrame(unsigned i)
{
    return i%Length==0 || (i/Length==5 && i%Length==Length/2);
}

int panelEdge(int scene, int t)
{
    constexpr int speeds[]={3,5,7,9,13,19};
    const int speed=speeds[scene], half=79/speed, phase=t%(2*half);
    return 8+speed*std::min(phase,2*half-phase);
}
bool reversingPanel(int scene, int t, int x, int y)
{
    const int start=panelEdge(scene,t);
    return x>=start && x<start+26 && y>=8 && y<65;
}

void draw(Frame& colour, Frame& motion, Frame& depth, unsigned i, const Mode& mode)
{
    const int s = i/Length, t = i%Length;
    const auto turn = [s](int k) {return s==3 ? 7*std::min(k,12-k) : 0;};
    for(int y=0;y<int(H);++y)
        for(int x=0;x<int(W);++x)
        {
            const bool fg = object(s,t,x,y);
            const int u = fg ? x-left(s,t) : x+turn(t);
            const bool check = ((u/7 + y/6)&1)!=0;
            std::array<uint8_t,4> rgb {uint8_t(25+(u*3+y)%152),uint8_t(check?68:155),uint8_t(51+(u+y*2)%174),255};
            if (s==0) rgb = {92,120,175,255};
            if (fg) rgb = {uint8_t(check?233:196),uint8_t(41+(s==2 ? 6*t : 0)),52,255};
            if (s==5 && t>=int(Length/2)) rgb = {uint8_t(238-rgb[1]),190,uint8_t(check?26:65),255};
            const int back = resetFrame(i) ? 0 : fg ? left(s,t-1)-left(s,t) : turn(t)-turn(t-1);
            _Float16 v[2] {static_cast<_Float16>(back),0};
            // Hit a block centre, a full 8x8 group and a discontinuity in the vector field.
            if (mode.badVector && t && ((x==12 && y==12) || (x>=64 && x<72 && y>=32 && y<40)))
                std::memcpy(v,&mode.badVector,2);
            float z = fg ? .18f : .82f;
            if (mode.gainOnly) z=(i&1) ? .25f : .75f; // Reject extra gain on every compatible depth pair.
            if (mode.inverted) z=1.f-z;
            if (mode.lines)
            {
                const uint8_t g=y<4 ? uint8_t(y) : x==24+t || y==24+t ? 232 : 79;
                rgb={g,g,g,255};
            }
            if (mode.reversing)
            {
                const bool cover=reversingPanel(s,t,x,y);
                rgb={65,87,119,255};
                if (cover) rgb={uint8_t(162+4*s),uint8_t(38+7*s),uint8_t(176-2*s),255};
                // Two clips deliberately omit the object's vector.
                const bool moving=cover && t>0 && s!=1 && s!=4;
                v[0]=_Float16(moving ? panelEdge(s,t-1)-panelEdge(s,t) : 0);
            }
            else if (mode.trail)
            {
                // A matte wall behind moving panels. A newly visible wall texel
                // has zero velocity even while the panel in front moves quickly.
                constexpr uint8_t red[]={98,105,112,118,160,52};
                const int start=7+8*std::min(t,8);
                const bool panel=y>=10 && y<62 && x>=start && x<start+28;
                rgb={panel ? red[s] : uint8_t(98),101,94,255};
                if (panel && s==5) rgb={55,146,193,255};
                // Same moving panel and vectors, only its earlier colour changes.
                if (mode.hidePast && t<6+(s&1)) rgb={98,101,94,255};
                v[0]=_Float16(panel && t>0 && t<=8 ? -8 : 0);
            }
            std::memcpy(colour.mapped+y*colour.pitch+x*4,rgb.data(),4);
            std::memcpy(motion.mapped+y*motion.pitch+x*4,v,4);
            std::memcpy(depth.mapped+y*depth.pitch+x*4,&z,4);
        }
}

nr::ColourFrame upload(Frame& f)
{
    const auto cmd=f.gpu.cmd;
    VkBufferImageCopy c {};
    c.bufferRowLength=f.pitch/4;
    c.bufferImageHeight=H;
    c.imageExtent={W,H,1};
    c.imageSubresource=layer;
    transition(cmd,f.image,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,all,0,transfer,
               VK_ACCESS_TRANSFER_WRITE_BIT);
    vkCmdCopyBufferToImage(cmd,f.staging,f.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,1,&c);
    transition(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,transfer,
               VK_ACCESS_TRANSFER_WRITE_BIT,all,rw);
    nr::ColourFrame out {};
    out.image=f.image;
    out.format=f.format;
    out.width=W;
    out.height=H;
    out.usage=bridgeUsage;
    return out;
}

// Inspect the actual inputs offered to the temporal model, independently
// of the surrogate's RGB output. Use only free planes in the test buffers.
void capturePair(VkCommandBuffer cmd,const Stage::NetworkMotion& pair,Frame& motion,Frame& colour)
{
    require(pair.history.image && pair.history.width==W && pair.history.height==H &&
            pair.history.format==VK_FORMAT_R16G16B16A16_SFLOAT,"Missing Fast history");
    require(pair.use && pair.motion.image && pair.motion.width==1 && pair.motion.height==1 &&
            pair.motion.format==VK_FORMAT_R16G16B16A16_SFLOAT,"Risk of moving aligned history twice");
    const auto read=[&](const nr::ColourFrame& f, Frame& dest, size_t offset) {
        require(offset+size_t(f.width)*f.height*8<=3*dest.plane,"Test readback overflow");
        VkBufferImageCopy c {};
        c.bufferOffset=offset;
        c.imageExtent={f.width,f.height,1};
        c.imageSubresource=layer;
        transition(cmd,f.image,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,all,
                   VK_ACCESS_MEMORY_WRITE_BIT,transfer,VK_ACCESS_TRANSFER_READ_BIT);
        vkCmdCopyImageToBuffer(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,dest.staging,1,&c);
        transition(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,transfer,
                   VK_ACCESS_TRANSFER_READ_BIT,all,rw);
    };
    read(pair.history,motion,motion.plane);
    read(pair.motion,colour,colour.plane*2);
}

void checkPair(const Frame& motion,const Frame& colour,int t)
{
    _Float16 zero[4];
    std::memcpy(zero,colour.mapped+2*colour.plane,8);
    require(float(zero[0])==0 && float(zero[1])==0,"Nonzero motion on aligned history");
    auto read=[&](int x,int y,int channel) {
        _Float16 f;
        std::memcpy(&f,motion.mapped+motion.plane+8*(W*y+x)+2*channel,2);
        return float(f);
    };
    for (int y=0;y<int(H);++y)
        for (int x=0;x<int(W);++x)
            for (int c=0;c<4;++c)
            {
                const float v=read(x,y,c);
                require(std::isfinite(v) && v>=0.f && v<=1.f && (c!=3 || v==1.f),"Invalid model history");
            }
    // Both the wall and the moving foreground must recover in their current
    // positions. Exclude the surrogate's filter footprint on both sides.
    const int start=7+8*std::min(t,8);
    for (int y=16;y<56;++y)
        for (int c=0;c<3;++c)
        {
            require(std::abs(read(start-4,y,c)-read(118,y,c))<=.02f,"Old foreground leaked into model history");
            require(std::abs(read(start+23,y,c)-read(start+13,y,c))<=.02f,"History lost moving foreground");
        }
}

// Odd period so both alternating slots see every value, including returns to 2.00.
constexpr float sweep[] = {1.f, 1.5f, 2.f, 2.5f, 3.f, 2.f, 2.f};
Clip run(Gpu& gpu, Surrogate& net, const char* shaders, Mode mode, bool warm=false, bool edit=false, bool direct=false)
{
    StageConfig cfg {};
    cfg.shaders=shaders;
    cfg.width=cfg.nr_width=W;
    cfg.height=cfg.nr_height=H;
    Frame colour {gpu}, motion {gpu}, depth {gpu};
    auto init = [&](Frame& f, VkFormat format) {
        cfg.frame_format = format;
        f.create(cfg,format);
    };
    init(motion,VK_FORMAT_R16G16_SFLOAT);
    init(depth,VK_FORMAT_R32_SFLOAT);
    init(colour,VK_FORMAT_R8G8B8A8_UNORM);
    auto& s=cfg.settings;
    s.passes_mode=mode.method>=0;
    s.passes=mode.method<0 ? unsigned(-mode.method) : 2u;
    s.fast_method=std::max(mode.method,0);
    s.fast_interleaved_passes=2;
    s.fast_interleaved_preset=mode.preset;
    s.fast_edit_strength=2.f;
    s.fast_strength=mode.strength;
    for (float& target : s.fast_passes) target=2.f;
    Stage stage(gpu,cfg);
    if (warm)
    {
        const std::atomic<bool> cancel {false};
        require(stage.prepare_fast(cancel,true),"Fast pipeline warmup failed");
        require(stage.prepare_fast_images(cancel,256ull<<20),"Fast image warmup failed");
    }
    Clip clip;
    unsigned total=0;
    for(unsigned i=0;i<N;++i)
    {
        if (edit)
        {
            s.fast_strength=sweep[i%std::size(sweep)];
            stage.set(s);
        }
        draw(colour,motion,depth,i,mode);
        const auto cmd=gpu.cmd;
        VK_OK(vkResetCommandBuffer(cmd,0));
        VK_OK(vkResetDescriptorPool(gpu.device,net.pool,0));
        VkCommandBufferBeginInfo bi {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK_OK(vkBeginCommandBuffer(cmd,&bi));
        StageFrame f {};
        f.reset=resetFrame(i) || mode.resetEveryFrame;
        f.after_upscale=false;
        f.output=f.colour=upload(colour);
        if (mode.hasDepth(i)) f.depth=upload(depth);
        f.depth_inverted=mode.inverted;
        f.depth_gain_only=mode.gainOnly;
        const bool valid=mode.hasMotion(i);
        f.fast_motion_available=valid;
        // Some callers provide a bound texture even when its contents are not valid guides.
        if (valid || (mode.intermittent && (i & 1))) f.motion=upload(motion);
        f.motion_scale_x=1.f/W;
        f.motion_scale_y=1.f/H;
        const bool il=mode.method==0 && valid;
        const bool restart=il && (f.reset || !i || !mode.hasMotion(i-1));
        unsigned calls=0;
        Stage::Network network = [&](uint32_t pass, const auto& p,const auto& n,bool reset) {
            if (mode.method<0 || restart) require(pass==calls, "Unexpected pass order");
            if (il) require(reset==restart, "Unexpected Interleaved reset");
            if (mode.method==0 && mode.preset==2 && !valid && f.motion.image)
                require(reset,"Bound invalid motion retained network history in spatial fallback");
            require(pass<s.passes,"Unexpected slot");
            if (mode.trail && il && !restart)
                capturePair(cmd,stage.network_motion(),motion,colour);
            ++calls;
            net.record(p,n);
        };
        auto result=colour.image;
        if (direct)
        {
            result=stage.record_for_readback(cmd,f,network);
            require(result && result!=colour.image,"AC direct readback did not run");
        }
        else
        {
            const unsigned actual=stage.record(cmd,f,network);
            require(actual==calls,"Wrong recorded network count");
        }
        const auto facts=stage.facts();
        const bool fb=mode.method==2 || mode.method==3;
        const bool spatial=mode.method==0 && mode.preset==2 && !valid;
        require(calls==(mode.method<0 ? s.passes : restart ? 2u : 1u),"Unexpected network count");
        require(facts.interleaved==il && bool(facts.il_missing)==(mode.method==0 && !valid) &&
                facts.fast_fallback==((fb && !valid) || spatial), "Wrong Fast branch");
        require(stage.pass_path()==(il ? 2u : spatial ? 3u : 1u),"Wrong menu pass path");
        if (mode.method>=0 && (valid || spatial || mode.method==1 || mode.method==4))
            require(facts.fast_passes==2.f,"Unexpected strength");
        total+=calls;
        transition(cmd,result,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,all,
                   VK_ACCESS_MEMORY_WRITE_BIT,transfer,VK_ACCESS_TRANSFER_READ_BIT);
        VkBufferImageCopy c {};
        c.bufferOffset=colour.plane;
        c.bufferRowLength=colour.pitch/4;
        c.bufferImageHeight=H;
        c.imageExtent={W,H,1};
        c.imageSubresource=layer;
        vkCmdCopyImageToBuffer(cmd,result,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,colour.staging,1,&c);
        if (direct)
            transition(cmd,result,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,transfer,
                       VK_ACCESS_TRANSFER_READ_BIT,all,rw);
        VkMemoryBarrier visible {VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        visible.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
        visible.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd,transfer,VK_PIPELINE_STAGE_HOST_BIT,0,1,&visible,0,nullptr,0,nullptr);
        VK_OK(vkEndCommandBuffer(cmd));
        VkSubmitInfo si {VK_STRUCTURE_TYPE_SUBMIT_INFO};
        si.commandBufferCount=1;
        si.pCommandBuffers=&cmd;
        VK_OK(vkQueueSubmit(gpu.queue,1,&si,VK_NULL_HANDLE));
        VK_OK(vkQueueWaitIdle(gpu.queue)); // Fixture-only synchronization for readback.
        net.clear();
        if (mode.trail && il && !restart) checkPair(motion,colour,i%Length);
        Image rgb;
        rgb.reserve(W*H*3);
        for (unsigned y=0;y<H;++y)
            for (unsigned x=0;x<W;++x)
            {
                const auto* p=colour.mapped+colour.plane+y*colour.pitch+x*4;
                require(p[3]==255,"Alpha changed");
                rgb.insert(rgb.end(),p,p+3);
            }
        clip.push_back(std::move(rgb));
    }
    std::printf("RUN method=%s frames=%u network_calls=%u\n",mode.name,N,total);
    return clip;
}

// Do not bless the candidate's CPU host or shared helpers by comparing two copies of it.
// The reference executable writes bytes from the pre-slider source tree, in the order below.
void acLock(Gpu& gpu,Surrogate& net,const char* before,const char* path,const char* shaders)
{
    static_assert(N==72 && W==128 && H==72);
    constexpr Mode cases[] = {
        {"ac-depth",0},
        {"ac-no-depth",0,2,true,false,false,false},
        {"ac-spatial",0,2,false,false,false,false},
        {"ac-mixed",0,2,true,true},
        {"ac-mixed-no-depth",0,2,true,true,false,false}
    };
    std::ifstream file(path,std::ios::binary);
    require(bool(file),"Missing independent AC reference");
    unsigned exact=0,returns=0,locked=0,overlap=0;
    for (const auto& mode : cases)
    {
        // The AC bridge reads the stage output directly, including with bound-but-invalid guides.
        const auto staged=run(gpu,net,before,mode);
        const auto warm=run(gpu,net,before,mode,true,false,true);
        const auto edits=run(gpu,net,before,mode,true,true,true);
        require(staged.size()==N && warm.size()==N && edits.size()==N,"Short AC clip");
        // The archived IL pair must still reproduce every pre-slider pixel.
        // Test the actual repair separately on the same host and exact input.
        const auto active=run(gpu,net,shaders,mode);
        const auto live=run(gpu,net,shaders,mode,true,true,true);
        require(active.size()==N && live.size()==N && active==run(gpu,net,shaders,mode,true,false,true),
                "Fast 2 cold/staged and warm/direct paths differ");
        Image reference(W*H*3);
        for (unsigned i=0;i<N;++i)
        {
            require(bool(file.read(reinterpret_cast<char*>(reference.data()),reference.size())),
                    "Truncated independent AC reference");
            const auto match=[&](const Image& current,const char* route) {
                require(current.size()==reference.size(),"Wrong AC image extent");
                const auto pos=std::mismatch(reference.begin(),reference.end(),current.begin());
                if (pos.first!=reference.end())
                {
                    const auto offset=pos.first-reference.begin();
                    throw std::runtime_error(std::string("AC 7c08ee4 mismatch ")+mode.name+" "+route+
                        " frame="+std::to_string(i)+" x="+std::to_string(offset/3%W)+
                        " y="+std::to_string(offset/(3*W))+" channel="+std::to_string(offset%3)+
                        " expected="+std::to_string(*pos.first)+" actual="+std::to_string(*pos.second));
                }
            };
            match(staged[i],"staged");
            match(warm[i],"warm-direct");
            exact+=W*H;
            if (sweep[i%std::size(sweep)]==2.f)
            {
                match(edits[i],"return-direct");
                returns+=W*H;
                require(live[i]==active[i],"Strength edit leaked into repaired 2.00 history");
            }
            const unsigned scene=i/Length,t=i%Length;
            if (mode.depth || scene==0 || scene==1 || scene==5 || resetFrame(i) ||
                !mode.hasMotion(i) || !mode.hasMotion(i-1))
            {
                match(active[i],"active");
                locked+=W*H;
            }
            else if (scene==3)
            {
                // The pan exposes seven columns per step. Lock the common
                // world-space interior, inset by two 8x8 stabilization blocks.
                const unsigned shift=7*std::min(t,Length-t);
                constexpr unsigned margin=16, travel=7*(Length/2);
                for (unsigned y=0;y<H;++y)
                {
                    const unsigned start=3*(W*y+travel+margin-shift);
                    const unsigned count=W-travel-2*margin;
                    require(std::equal(reference.begin()+start,reference.begin()+start+3*count,
                                       active[i].begin()+start),"Camera pan changed the stable interior");
                    overlap+=count;
                }
            }
        }
    }
    require(file.peek()==std::char_traits<char>::eof() && !file.bad(),"Oversized or unreadable AC reference");
    require(exact==3317760 && returns==1382400,"Incomplete AC lock coverage");
    std::printf("PASS AC 7c08ee4 independent core: %u pixels per staged and warm-direct route, "
                "%u direct pixels on 2.00 returns\n",exact,returns);
    // Three fully locked 72-frame routes. The two no-depth routes add
    // 39 and 66 full frames, then 11 and 2 partial pan frames respectively.
    require(locked==321*W*H && overlap==13*54*H,"Incomplete active Fast 2 reference coverage");
    std::printf("PASS active Fast 2 vs 7c08ee4: %u whole-frame and %u pan-interior pixels, "
                "%u cold/warm and %u neutral return pixels\n",locked,overlap,exact,returns);
}

struct Metric
{
    uint64_t sum=0, count=0, diff=0, pairs=0;
    void add(int err, int prev, bool temporal)
    {
        sum+=std::abs(err);
        ++count;
        if (temporal)
        {
            diff+=std::abs(err-prev);
            ++pairs;
        }
    }
    void print(const char* mode,const char* scene) const
    {
        require(count && pairs,"Empty comparison");
        std::printf("METRIC method=%s scene=%s rgb_mae=%.6f delta_mae=%.6f samples=%llu temporal=%llu\n",
                    mode,scene,double(sum)/count,double(diff)/pairs,
                    static_cast<unsigned long long>(count),static_cast<unsigned long long>(pairs));
    }
};

using Scores = std::array<Metric,std::size(scenes)+2>;
Scores report(const Clip& ref,const Clip& clip, const char* mode)
{
    Scores result {};
    Metric allPixels, revealed;
    for(unsigned s=0;s<std::size(scenes);++s)
    {
        Metric part;
        for(unsigned t=0;t<Length;++t)
        {
            const unsigned i=s*Length+t;
            for(size_t k=0;k<ref[i].size();++k)
            {
                const bool history=!resetFrame(i);
                const int err=int(clip[i][k])-ref[i][k];
                const int prev=history ? int(clip[i-1][k])-ref[i-1][k] : 0;
                part.add(err,prev,history);
                allPixels.add(err,prev,history);
                const int x=int(k/3%W), y=int(k/3/W);
                if (s==4 && t && object(s,t-1,x,y) && !object(s,t,x,y))
                    revealed.add(err,prev,true);
            }
        }
        part.print(mode,scenes[s]);
        result[s]=part;
    }
    revealed.print(mode,"revealed-pixels");
    allPixels.print(mode,"all");
    result[std::size(scenes)]=revealed;
    result.back()=allPixels;
    return result;
}
// Report all individual scenes above. Score object motion, pan and reveal
// together, without diluting the result with static frames or re-counting
// the revealed-pixel subset. Both paths use exactly the same Legacy 2 target.
bool movingGuard(const Scores& next,const Scores& before,const char* label)
{
    Metric current{},previous{};
    auto delta=[&](unsigned i,const char* scene) {
        const auto& a=next[i];
        const auto& b=before[i];
        require(a.count==b.count && a.pairs==b.pairs,"Unequal moving samples");
        std::printf("CHANGE vs=cd78fe0 path=%s scene=%s rgb_mae=%+.6f delta_mae=%+.6f\n",
                    label,scene,(double(a.sum)-b.sum)/a.count,(double(a.diff)-b.diff)/a.pairs);
    };
    for (unsigned i : {2u,3u,4u})
    {
        delta(i,scenes[i]);
        const auto add=[i](Metric& into,const Scores& from) {
            into.sum+=from[i].sum;
            into.count+=from[i].count;
            into.diff+=from[i].diff;
            into.pairs+=from[i].pairs;
        };
        add(current,next);
        add(previous,before);
    }
    delta(std::size(scenes),"revealed-pixels");
    require(current.count==3*Length*W*H*3 && current.pairs==3*(Length-1)*W*H*3,
            "Incomplete moving comparison");
    previous.print("cd78fe0",label);
    current.print("active",label);
    return current.sum<=previous.sum && current.diff<=previous.diff;
}

#include "fast_reveal.inl"
} // namespace

int main(int argc,char** argv)
try
{
    require(argc>=3 && argc<=7,"Usage: fast217 surrogate.spv current-spv [prior-spv [pre-slider-spv [AC.rgb [before-spv]]]]");
    option("NR_RENODX_ROBUST","1");
    option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");
    option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;
    gpu.open(false);
    Surrogate net(gpu,argv[1]);
    if (argc==4 && !std::strcmp(argv[3],"--reveal"))
        return fastReveal(gpu,net,argv[2]);
    const char* before=argc==7 ? argv[6] : argv[2];
    if (argc>=6) acLock(gpu,net,before,argv[5],argv[2]);
    const auto checkPreSlider=[&](const Clip& active,const Mode& mode,const char* message) {
        if (argc<5) return;
        const auto original=run(gpu,net,argv[4],mode);
        if (argc==7 && mode.vectors)
            require(run(gpu,net,before,mode)==original,message);
        if (argc!=7 || mode.depth || !mode.vectors)
            require(active==original,message);
    };
    const auto ref=run(gpu,net,argv[2],{"legacy-2",-2});
    const auto one=run(gpu,net,argv[2],{"legacy-1",-1});
    require(one!=ref,"Ineffective second legacy pass");
    const auto single=report(ref,one,"legacy-1");
    const auto fresh=run(gpu,net,argv[2],{"preset-2-reset",0,2,true,false,true});
    const auto resetScore=report(ref,fresh,"preset-2-reset");
    // The stack's intermediate UNORM encode/decode can round differently from a fresh
    // Interleaved pair. Bound its mean error rather than requiring bit-exact Legacy.
    require(resetScore.back().sum<=resetScore.back().count,"Fresh pair differs by over one RGB level on average");
    Scores candidate {};
    constexpr Mode methods[]={{"preset-1",0,1},{"extrapolation",1},{"feedback",2},{"hybrid",3},
                              {"edit",4},{"preset-2",0,2}};
    for (auto m : methods)
    {
        const auto out=run(gpu,net,argv[2],m);
        const auto score=report(ref,out,m.name);
        const bool pair=m.method==0 && m.preset==2;
        if (pair)
        {
            candidate=score;
            for (unsigned i=0;i<N;++i)
                if (resetFrame(i)) require(out[i]==fresh[i],"Old image survived reset or cut");
            require(candidate.back().sum<single.back().sum && candidate.back().diff<single.back().diff,
                    "Two-slot estimate regressed to single-pass error");
        }
        m.vectors=false;
        const std::string label=std::string(m.name)+"-no-vectors";
        m.name=label.c_str();
        const auto fallback=run(gpu,net,argv[2],m);
        if (pair)
        {
            const auto spatial=report(ref,fallback,m.name);
            require(spatial.back().sum<single.back().sum && spatial.back().diff<single.back().diff,
                    "Spatial fallback regressed to single-pass error");
            const Mode intermittent {"preset-2-intermittent",0,2,true,true};
            const auto mixed=run(gpu,net,argv[2],intermittent);
            for (unsigned i=0;i<N;++i)
                if (!intermittent.hasMotion(i))
                    require(mixed[i]==fallback[i],"Missing motion retained a temporal contribution");
                else if (resetFrame(i) || !intermittent.hasMotion(i-1))
                    require(mixed[i]==fresh[i],"Stale history after vector recovery");
            report(ref,mixed,intermittent.name);
            const auto editedMixed=run(gpu,net,argv[2],intermittent,true,true);
            const auto editedSpatial=run(gpu,net,argv[2],m,true,true);
            const auto editedReset=run(gpu,net,argv[2],{"edited-reset",0,2,true,false,true},true,true);
            for (unsigned i=0;i<N;++i)
            {
                if (!intermittent.hasMotion(i))
                    require(editedMixed[i]==editedSpatial[i],"Live edit retained motion during dropout");
                else if (resetFrame(i) || !intermittent.hasMotion(i-1))
                    require(editedMixed[i]==editedReset[i],"Live edit retained stale history on return");
                if (sweep[i%std::size(sweep)]==2.f)
                    require(editedMixed[i]==mixed[i],"Live edit changed neutral after motion change");
            }
            checkPreSlider(mixed,intermittent,"Mixed 2.00 changed versus 7c08ee4");
            std::puts("PASS live 1.00-3.00 with 1/2/3 missing-vector frames and exact recovery");
            require(out==run(gpu,net,argv[2],{"preset-2-warm",0,2},true),"Warm output mismatch");
            require(fallback==run(gpu,net,argv[2],m,true),"Warm fallback mismatch");
            require(mixed==run(gpu,net,argv[2],intermittent,true),"Warm recovery mismatch");
            require(fresh==run(gpu,net,argv[2],{"preset-2-reset-warm",0,2,true,false,true},true),
                    "Warm reset mismatch");
            std::printf("PASS cold vs warm, %u matching pixels across four clips\n",unsigned(4*N*W*H));
            for (bool motion : {false,true})
            {
                const Mode live {motion ? "strength-live" : "strength-spatial",0,2,motion};
                const auto& original=motion ? out : fallback;
                checkPreSlider(original,live,"Default pixels changed versus 7c08ee4");
                const auto edited=motion ? run(gpu,net,argv[2],live,true,true) : editedSpatial;
                bool changed[std::size(sweep)] {};
                for (unsigned i=0;i<N;++i)
                {
                    const auto j=i%std::size(sweep);
                    if (sweep[j]==2.f)
                        require(edited[i]==original[i],"Strength edit leaked into default history");
                    else if (edited[i]!=original[i]) changed[j]=true;
                }
                for (unsigned j=0;j<std::size(sweep);++j)
                    require(sweep[j]==2.f || changed[j],"Strength control had no effect at "+std::to_string(sweep[j]));
                std::printf("PASS %s: 1.00 to 3.00, exact returns to 2.00\n",live.name);
            }
        }
        else if (m.method==1 || m.method==4) require(fallback==out,label+" unexpectedly used motion");
        else require(fallback==one, label+" differs from single pass");
    }
    Mode noDepth {"preset-2-no-depth",0};
    noDepth.depth=false;
    const auto unguided=run(gpu,net,argv[2],noDepth);
    const auto noDepthScore=report(ref,unguided,noDepth.name);
    for (unsigned i=0;i<N;++i)
        if (resetFrame(i)) require(fresh[i]==unguided[i],"Reset output changed without depth");
    require(noDepthScore.back().sum<single.back().sum && noDepthScore.back().diff<single.back().diff,
            "No-depth estimate regressed to single-pass error");
    const auto plainSweep=run(gpu,net,argv[2],noDepth,true,true);
    Mode guided {"gain-only",0};
    guided.gainOnly=true;
    require(unguided==run(gpu,net,argv[2],guided),"Additional depth changed neutral pixels");
    const auto protectedSweep=run(gpu,net,argv[2],guided,true,true);
    guided.inverted=true;
    require(protectedSweep==run(gpu,net,argv[2],guided,true,true),"Depth polarity changed gain");
    unsigned veto=0;
    for (unsigned i=0;i<N;++i)
    {
        const bool reject=!resetFrame(i) && sweep[i%std::size(sweep)]>2.f &&
                          sweep[(i-1)%std::size(sweep)]>2.f && guided.hasDepth(i) && guided.hasDepth(i-1);
        require(protectedSweep[i]==(reject ? unguided[i] : plainSweep[i]),
                "Depth compared across dropout or modified underlying slots");
        veto+=reject && protectedSweep[i]!=plainSweep[i];
    }
    require(veto,"No additional gain was suppressed by depth");
    std::printf("PASS depth veto on %u frames, polarity, guide dropout and neutral equality\n",veto);
    Mode invalid=noDepth;
    invalid.name="invalid-vector";
    invalid.badVector=0x7e00; // qNaN in RG16F
    const auto damaged=run(gpu,net,argv[2],invalid);
    invalid.badVector=0x7c00; // positive infinity
    require(damaged==run(gpu,net,argv[2],invalid),"NaN and infinite vector recovery differ");
    invalid.badVector=0x7bff; // largest finite half
    const auto extreme=run(gpu,net,argv[2],invalid);
    for (unsigned i=0;i<N;++i)
        if (resetFrame(i))
            require(extreme[i]==unguided[i] && damaged[i]==unguided[i],"Invalid guide survived cut");
    std::puts("PASS nonfinite and extreme vectors at isolated taps and 8x8 blocks");
    for (bool motion : {false,true})
    {
        Mode lines {"lines",0,2,motion};
        lines.lines=true;
        const auto neutral=run(gpu,net,argv[2],lines);
        const auto adjusted=run(gpu,net,argv[2],lines,false,true);
        for (unsigned i=0;i<N;++i)
        {
            const float value=sweep[i%std::size(sweep)];
            if (value==2.f) require(neutral[i]==adjusted[i],"Thin detail affected neutral history");
            if (value<=2.f) continue;
            const unsigned pos=24+i%Length;
            for (unsigned j=0;j<3;++j)
            {
                for (unsigned x=0;x<W;++x) if (x!=pos)
                    require(neutral[i][3*(W*pos+x)+j]==adjusted[i][3*(W*pos+x)+j],"Boosted horizontal ridge");
                for (unsigned y=5;y<H;++y) if (y!=pos)
                    require(neutral[i][3*(W*y+pos)+j]==adjusted[i][3*(W*y+pos)+j],"Boosted vertical ridge");
                for (unsigned x=0;x<W;++x)
                    require(neutral[i][3*x+j]==adjusted[i][3*x+j],"Black bar changed");
            }
        }
    }
    std::puts("PASS moving horizontal and vertical ridges, black bars, exact neutral returns");
    if (argc>=5)
    {
        checkPreSlider(unguided,noDepth,"No-depth default changed versus 7c08ee4");
        std::printf("PASS 7c08ee4 vs pre-repair, %u matching pixels with depth, without depth and without motion\n",
                    unsigned(3*N*W*H));
    }
    if (argc==7)
    {
        const auto depth=report(ref,run(gpu,net,before,{"cd78fe0-depth",0}),"cd78fe0-depth");
        const auto plain=report(ref,run(gpu,net,before,noDepth),"cd78fe0-no-depth");
        const bool depthOk=movingGuard(candidate,depth,"moving-depth");
        const bool plainOk=movingGuard(noDepthScore,plain,"moving-no-depth");
        require(depthOk && plainOk,"Moving RGB or temporal regression against cd78fe0");
    }
    if (argc>=4)
    {
        const auto prior=run(gpu,net,argv[3],{"preset-2-prior",0,2});
        for (unsigned i=0;i<N;++i)
            if (resetFrame(i)) require(fresh[i]==prior[i],"Reset output changed versus prior shader");
        const auto baseline=report(ref,prior,"preset-2-prior");
        noDepth.name="preset-2-prior-no-depth";
        const auto oldNoDepth=report(ref,run(gpu,net,argv[3],noDepth),noDepth.name);
        auto guard = [](const Scores& next,const Scores& previous,const std::string& label) {
            for (size_t i=0;i<previous.size();++i)
                require(next[i].sum<=previous[i].sum && next[i].diff<=previous[i].diff,
                        label+" RGB or temporal regression against prior shader in metric "+std::to_string(i));
        };
        guard(candidate,baseline,"Depth");
        guard(noDepthScore,oldNoDepth,"No depth");
    }
    std::puts("PASS real RenoDX Vulkan, nonlinear synthetic network, temporal scenarios and fallback");
    return 0;
}
catch (const std::exception& ex)
{
    std::fprintf(stderr,"FAIL Fast temporal test: %s\n",ex.what());
    return 1;
}
