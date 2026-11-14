#define VK_NO_PROTOTYPES
#define _GNU_SOURCE
#include <vulkan/vulkan.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <dlfcn.h>
static PFN_vkGetInstanceProcAddr real_gipa;
static PFN_vkGetPhysicalDeviceProperties pr;
static PFN_vkGetPhysicalDeviceProperties2 pr2,pr2k;
static void describe(VkPhysicalDeviceProperties *p){
    if(p->deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU){
        static int printed;
        if(!printed++){fprintf(stderr,"TEST ONLY deviceType CPU -> INTEGRATED; driver and capabilities unchanged: %s\n",p->deviceName);}
        p->deviceType=VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU;
    }
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties(VkPhysicalDevice d,VkPhysicalDeviceProperties*p){pr(d,p);describe(p);}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties2(VkPhysicalDevice d,VkPhysicalDeviceProperties2*p){pr2(d,p);describe(&p->properties);}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties2KHR(VkPhysicalDevice d,VkPhysicalDeviceProperties2*p){pr2k(d,p);describe(&p->properties);}
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetInstanceProcAddr(VkInstance i,const char*n){
    if(!real_gipa){
        void *lib=dlopen("/usr/lib/x86_64-linux-gnu/libvulkan.so.1",RTLD_NOW|RTLD_LOCAL|RTLD_DEEPBIND);
        if(!lib || !(real_gipa=(PFN_vkGetInstanceProcAddr)dlsym(lib,"vkGetInstanceProcAddr"))){fprintf(stderr,"Vulkan loader missing\n");abort();}
    }
    PFN_vkVoidFunction p=real_gipa(i,n);if(!p)return p;
    if(!strcmp(n,"vkGetInstanceProcAddr"))return (PFN_vkVoidFunction)vkGetInstanceProcAddr;
    if(!strcmp(n,"vkGetPhysicalDeviceProperties")){pr=(PFN_vkGetPhysicalDeviceProperties)p;return (PFN_vkVoidFunction)vkGetPhysicalDeviceProperties;}
    if(!strcmp(n,"vkGetPhysicalDeviceProperties2")){pr2=(PFN_vkGetPhysicalDeviceProperties2)p;return (PFN_vkVoidFunction)vkGetPhysicalDeviceProperties2;}
    if(!strcmp(n,"vkGetPhysicalDeviceProperties2KHR")){pr2k=(PFN_vkGetPhysicalDeviceProperties2)p;return (PFN_vkVoidFunction)vkGetPhysicalDeviceProperties2KHR;}
    return p;
}
