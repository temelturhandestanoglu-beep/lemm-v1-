#!/bin/sh
# MochizukiNrRuntime.dll with mingw-w64 GCC 13 (xpack-mingw-w64-gcc-13.2.0-1): the sources and defines of
# tools/build-mochizuki-runtime.cmd (MSVC). GEN holds the glslang 16.5.0 headers that script makes (rdna3_probe/*.h,
# stage_stats.h, seq_scrub.h); VKH the Vulkan headers; VKLIB a vulkan-1 import library.
set -e
UP=third_party/mochizuki
M=OptiScaler/dlssnr/backend/mochizuki_runtime
OUT=${OUT:-out}; OBJ=$OUT/obj; mkdir -p "$OBJ"
NR_DEFINES="-DNR_GEMM_WIDE_MT=64 -DNR_GEMM_WIDE_NT=256 -DNR_GEMM_PROJ_MT=32 -DNR_GEMM_PROJ_NT=128 -DNR_PROJW_MIN_TOKENS=768 -DNR_GEMM_REMAP_HOST=1 -DNR_FFWD_WGW=4 -DNR_FFWD_GMAJOR=1 -DNR_UPSVIEW_VEC=1 -DNR_REPACK_VEC=1 -DNR_WIDE_UPS_MASK=7 -DNR_PERSIST_DF=1 -DNR_DS_FUSE=15 -DNR_DECUPS_VEC=16 -DNR_DECQ_SMALL=1 -DNR_PERSIST_DS_MASK=7 -DNR_PERSIST_UPS_MASK=7 -DNR_REPACK_FOLD=1 -DNR_STRAG_PCT=25 -DNR_PERSIST_ONE_MASK=6 -DNR_NOISE_FIELD=1 -DNR_FFWD_FM2_MIN_TOKENS=2560 -DNR_POST_ALPHA=1 -DNR_TCHAIN_TILES=1"
CFLAGS="-std=c++20 -O2 -DNOMINMAX -D_CRT_SECURE_NO_WARNINGS -DNDEBUG -DNR_INT4=1 -DNR_LEMMY_NATIVE_UI=1 -D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00 -frandom-seed=mochizuki -w"
INC="-I$VKH -I$UP/windows/src/core -I$M/compat -I$M/mingw_compat -IOptiScaler/dlssnr/backend/lmxxf_runtime -I$GEN -I$GEN/rdna3_probe"
MZI="-DvkCreateComputePipelines=mzi_vkCreateComputePipelines -DvkCreateShaderModule=mzi_vkCreateShaderModule -DvkCreateDescriptorSetLayout=mzi_vkCreateDescriptorSetLayout -DvkCreatePipelineLayout=mzi_vkCreatePipelineLayout -DvkCreatePipelineCache=mzi_vkCreatePipelineCache -DvkDestroyPipelineCache=mzi_vkDestroyPipelineCache"
CXX=x86_64-w64-mingw32-g++
$CXX $CFLAGS $NR_DEFINES $MZI $INC -c $UP/windows/src/core/nr_runtime.cpp -o $OBJ/nr_runtime.o &
$CXX $CFLAGS $INC -c $UP/windows/src/core/nr_native_plan.cpp -o $OBJ/nr_native_plan.o &
$CXX $CFLAGS $INC -c $UP/windows/src/core/nr_renodx.cpp -o $OBJ/nr_renodx.o &
$CXX $CFLAGS $INC -c $M/mz_interpose.cpp -o $OBJ/mz_interpose.o &
$CXX $CFLAGS $INC -DLMXXF_NR_RUNTIME_EXPORTS -c $M/MochizukiNrRuntime.cpp -o $OBJ/MochizukiNrRuntime.o &
$CXX $CFLAGS $INC -c $M/mz_rdna3.cpp -o $OBJ/mz_rdna3.o &
wait
for o in nr_runtime nr_native_plan nr_renodx mz_interpose MochizukiNrRuntime mz_rdna3; do test -f $OBJ/$o.o || { echo "FAIL: $o"; exit 1; }; done
$CXX -shared -o $OUT/MochizukiNrRuntime.dll $OBJ/MochizukiNrRuntime.o $OBJ/mz_interpose.o $OBJ/mz_rdna3.o $OBJ/nr_runtime.o \
    $OBJ/nr_native_plan.o $OBJ/nr_renodx.o -L"$VKLIB" -lvulkan-1 -ld3d12 -lshell32 -luser32 -lole32 \
    -static -static-libgcc -static-libstdc++ -s -Wl,--no-insert-timestamp,--disable-auto-image-base,--image-base,0x180000000,--dynamicbase,--high-entropy-va
echo BUILD_OK $OUT/MochizukiNrRuntime.dll
