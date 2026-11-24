// Independent binary oracle: dispatch the unmodified, shipped Mochizuki SPIR-V
// on the same FP16 source and network result fed to the production HLSL test.
#include "f5_vulkan_dispatch.h"
#include "../third_party/mochizuki/windows/src/core/nr_fast.hpp"
#include <filesystem>
namespace fs = std::filesystem;
int main(int argc,char** argv)
{
    if(argc!=7)return 2;
    const fs::path dir=argv[1], shaders=argv[2];
    const unsigned w=std::stoul(argv[3]),h=std::stoul(argv[4]),qw=(w+3)/4,qh=(h+3)/4;
    const std::string stage=argv[6];
    auto settings=nr::fast::Settings{};
    auto apply=nr::fast::apply_push(w,h,settings);
    apply.k=std::stof(argv[5]);
    const bool prep=stage=="Prep",box=stage=="Coefficients"||stage=="Mean",solve=stage=="Coefficients";
    const nr::fast::PrepPush pp{{w,h},{qw,qh},0};
    const nr::fast::BoxPush bp{{qw,qh},4,solve,.001f};
    Run r;
    auto S=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,U=VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
    std::vector<VkDescriptorType> types;
    std::vector<const char*> saveNames;
    auto bind=[&](VkDescriptorType type,VkFormat format,bool quarter,const char* load,const char* save=nullptr) {
        unsigned bytes=format==VK_FORMAT_R32G32B32A32_SFLOAT?16:format==VK_FORMAT_R16G16_SFLOAT?4:8;
        r.image(quarter?qw:w,quarter?qh:h,format,bytes);
        auto b=r.images.back().transfer;
        if(load) {std::ifstream in(dir/load,std::ios::binary);need(bool(in.read((char*)b.data,b.bytes)),load);}
        types.push_back(type);saveNames.push_back(save);
    };
    auto fp16=VK_FORMAT_R16G16B16A16_SFLOAT, rg16=VK_FORMAT_R16G16_SFLOAT, fp32=VK_FORMAT_R32G32B32A32_SFLOAT;
    if(prep) {
        bind(S,fp16,false,"source");bind(U,fp16,false,"model");bind(U,rg16,false,nullptr,"mochi-fine");
        bind(U,fp32,true,nullptr,"mochi-a");bind(U,fp32,true,nullptr,"mochi-b");
    } else if(box) {
        bind(S,fp32,true,solve?"mochi-a":"mochi-ca");bind(S,fp32,true,solve?"mochi-b":"mochi-cb");
        bind(U,fp32,true,nullptr,solve?"mochi-ca":"mochi-ma");bind(U,fp32,true,nullptr,solve?"mochi-cb":"mochi-mb");
    } else {
        bind(S,fp16,false,"source");bind(S,rg16,false,"mochi-fine");
        bind(S,fp32,true,"mochi-ma");bind(S,fp32,true,"mochi-mb");
        bind(U,fp16,false,"model","mochi-output");bind(S,rg16,false,"mochi-fine");
        bind(U,fp32,true,nullptr);bind(U,fp32,true,nullptr);
    }
    std::vector<VkDescriptorSetLayoutBinding> bindings;
    for(unsigned j=0;j<types.size();++j) bindings.push_back({j,types[j],1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr});
    VkDescriptorSetLayoutCreateInfo sl{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    sl.bindingCount=bindings.size();sl.pBindings=bindings.data();ck(vkCreateDescriptorSetLayout(r.dev,&sl,nullptr,&r.sl));
    VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT,0,static_cast<unsigned>(prep?sizeof(pp):box?sizeof(bp):sizeof(apply))};
    VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pl.setLayoutCount=1;pl.pSetLayouts=&r.sl;pl.pushConstantRangeCount=1;pl.pPushConstantRanges=&pc;
    ck(vkCreatePipelineLayout(r.dev,&pl,nullptr,&r.pl));
    VkDescriptorPoolSize sizes[]={{S,8},{U,8}};
    VkDescriptorPoolCreateInfo pool{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    pool.maxSets=1;pool.poolSizeCount=2;pool.pPoolSizes=sizes;ck(vkCreateDescriptorPool(r.dev,&pool,nullptr,&r.dp));
    VkDescriptorSetAllocateInfo set{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    set.descriptorPool=r.dp;set.descriptorSetCount=1;set.pSetLayouts=&r.sl;ck(vkAllocateDescriptorSets(r.dev,&set,&r.ds));
    VkSamplerCreateInfo sampler{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};
    sampler.magFilter=sampler.minFilter=VK_FILTER_NEAREST;
    sampler.addressModeU=sampler.addressModeV=sampler.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
    ck(vkCreateSampler(r.dev,&sampler,nullptr,&r.sampler));
    for(unsigned i=0;i<types.size();++i) {
        VkDescriptorImageInfo image{types[i]==S?r.sampler:VK_NULL_HANDLE,r.images[i].view,VK_IMAGE_LAYOUT_GENERAL};
        VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
        write.dstSet=r.ds;write.dstBinding=i;write.descriptorType=types[i];write.descriptorCount=1;write.pImageInfo=&image;
        vkUpdateDescriptorSets(r.dev,1,&write,0,nullptr);
    }
    auto file=shaders/(prep?"st_prep_direct16.spv":box?"st_box.spv":"st_apply_direct16.spv");
    std::ifstream in(file,std::ios::binary|std::ios::ate);need(bool(in),"missing upstream SPIR-V");
    size_t bytes=in.tellg();std::vector<uint32_t> words(bytes/4);in.seekg(0);in.read((char*)words.data(),bytes);
    VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};sm.codeSize=bytes;sm.pCode=words.data();
    VkShaderModule module;ck(vkCreateShaderModule(r.dev,&sm,nullptr,&module));
    VkComputePipelineCreateInfo pipe{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    pipe.layout=r.pl;pipe.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};pipe.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;
    pipe.stage.module=module;pipe.stage.pName="main";ck(vkCreateComputePipelines(r.dev,0,1,&pipe,nullptr,&r.pipe));
    vkDestroyShaderModule(r.dev,module,nullptr);
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};ck(vkBeginCommandBuffer(r.cmd,&begin));
    auto copy=[&](const Img& i,bool upload) {
        VkBufferImageCopy region{};region.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};region.imageExtent={i.w,i.h,1};
        if(upload)vkCmdCopyBufferToImage(r.cmd,i.transfer.b,i.i,VK_IMAGE_LAYOUT_GENERAL,1,&region);
        else vkCmdCopyImageToBuffer(r.cmd,i.i,VK_IMAGE_LAYOUT_GENERAL,i.transfer.b,1,&region);
    };
    for(const auto& i:r.images) {
        VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        b.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED;b.newLayout=VK_IMAGE_LAYOUT_GENERAL;
        b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;b.image=i.i;
        b.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};b.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
        vkCmdPipelineBarrier(r.cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&b);
        copy(i,true);
    }
    r.barrier();
    vkCmdBindPipeline(r.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,r.pipe);
    vkCmdBindDescriptorSets(r.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,r.pl,0,1,&r.ds,0,nullptr);
    vkCmdPushConstants(r.cmd,r.pl,pc.stageFlags,0,pc.size,prep?(const void*)&pp:box?(const void*)&bp:&apply);
    vkCmdDispatch(r.cmd,((box?qw:w)+15)/16,((box?qh:h)+15)/16,1);
    r.barrier();
    for(unsigned i=0;i<r.images.size();++i) if(saveNames[i]) copy(r.images[i],false);
    VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    host.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(r.cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,0,nullptr);
    ck(vkEndCommandBuffer(r.cmd));VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount=1;submit.pCommandBuffers=&r.cmd;ck(vkQueueSubmit(r.queue,1,&submit,0));ck(vkQueueWaitIdle(r.queue));
    for(unsigned i=0;i<r.images.size();++i) if(saveNames[i]) {
        const auto b=r.images[i].transfer;
        std::ofstream out(dir/saveNames[i],std::ios::binary);out.write((const char*)b.data,b.bytes);need(bool(out),saveNames[i]);
    }
}
