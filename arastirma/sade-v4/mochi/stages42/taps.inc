// Standalone test harness only. 0=input, 1=explicit temporal source, 2=network answer.
// The first call has no temporal source. Both initial calls are retained.
struct Taps {
    static constexpr size_t plane=side*side*8;
    static constexpr unsigned first=3;
    VkDevice d; VkBuffer buf{}; VkDeviceMemory mem{}; void* ptr{};
    std::vector<unsigned char> donor;
    unsigned mask=0;
    std::ofstream capture;
    Taps(Gpu &gpu):d(gpu.device),donor(plane*3) {
        VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        b.size=plane*9; b.usage=VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT;
        VK_OK(vkCreateBuffer(d,&b,nullptr,&buf));
        VkMemoryRequirements r{};vkGetBufferMemoryRequirements(d,buf,&r);
        VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        ai.allocationSize=r.size;
        constexpr unsigned flags=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        for(;ai.memoryTypeIndex<gpu.memory.memoryTypeCount;++ai.memoryTypeIndex)
            if ((r.memoryTypeBits&(1u<<ai.memoryTypeIndex)) &&
                (gpu.memory.memoryTypes[ai.memoryTypeIndex].propertyFlags&flags)==flags) break;
        require(ai.memoryTypeIndex<gpu.memory.memoryTypeCount,"tap memory");
        VK_OK(vkAllocateMemory(d,&ai,nullptr,&mem)); VK_OK(vkBindBufferMemory(d,buf,mem,0));
        VK_OK(vkMapMemory(d,mem,0,b.size,0,&ptr));
    }
    ~Taps(){vkUnmapMemory(d,mem);vkDestroyBuffer(d,buf,nullptr);vkFreeMemory(d,mem,nullptr);}
    void start(size_t index,const std::string& path){
        // Zero intervention for the clean and ordinary event blocks.
        constexpr unsigned modes[]={0,0,2,1,3,4};
        require(index<6,"unknown block"); mask=modes[index];
        capture.exceptions(std::ios::failbit|std::ios::badbit);
        capture.open(path+".fp16",std::ios::binary);
    }
    void begin(){
        std::memset(ptr,0,plane*6);
        std::memcpy(static_cast<unsigned char*>(ptr)+6*plane,donor.data(),3*plane);
    }
    void tap(VkCommandBuffer cmd,const nr::ColourFrame& f,unsigned t,unsigned call,unsigned kind){
        require(f.image && f.format==VK_FORMAT_R16G16B16A16_SFLOAT && f.width==side && f.height==side &&
                f.before==VK_IMAGE_LAYOUT_GENERAL && f.after==VK_IMAGE_LAYOUT_GENERAL,"tap shape");
        VkBufferImageCopy c{}; c.imageSubresource=layer;
        if(t==first && (mask & (1u<<kind))){
            // Diagnostic intervention only. No production shader has coordinates or a clean twin.
            c.bufferRowLength=side; c.imageOffset={32+8*int(first-1),21,0};
            c.imageExtent={8,279,1};
            c.bufferOffset=(6+kind)*plane+8*(c.imageOffset.y*side+c.imageOffset.x);
            transition(cmd,f.image,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,
                       all,rw,transfer,VK_ACCESS_TRANSFER_WRITE_BIT);
            vkCmdCopyBufferToImage(cmd,buf,f.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,1,&c);
            transition(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,
                       transfer,VK_ACCESS_TRANSFER_WRITE_BIT,all,rw);
        }
        c.bufferRowLength=side; c.bufferOffset=(3*call+kind)*plane;
        c.imageOffset={0,0,0}; c.imageExtent={side,side,1};
        transition(cmd,f.image,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
                   all,rw,transfer,VK_ACCESS_TRANSFER_READ_BIT);
        vkCmdCopyImageToBuffer(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,buf,1,&c);
        transition(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,
                   transfer,VK_ACCESS_TRANSFER_READ_BIT,all,rw);
    }
    void save(size_t index,unsigned t,unsigned calls){
        if(t==first && index==0)std::memcpy(donor.data(),ptr,3*plane);
        capture.write(static_cast<const char*>(ptr),calls*3*plane);
        if(t==7)capture.close();
    }
};
