@echo off
rem Build only MochizukiNrRuntime.dll from the pinned Mochi v0.1.0 core and the custom host.
rem Full verified official and legacy assets are assembled by packaging\v110\build.py.
rem Run from an MSVC developer prompt. Needs the Vulkan SDK 1.4.357 or newer (VULKAN_SDK) and Python;
rem glslang 16.5.0, the version the upstream shaders are pinned to, is downloaded on first use.
setlocal
cd /d "%~dp0.."
set "OUT=%~1"
if not defined OUT set "OUT=exports\mochizuki-runtime"
python tools\build-nr-fast-single.py --verify || exit /b 1
set "UP=third_party\mochizuki"
set "OBJ=%OUT%\obj"
if not exist "%OBJ%" mkdir "%OBJ%"

where cl.exe >nul 2>&1
if errorlevel 1 (
  echo FAIL: cl.exe not found; run from an MSVC developer prompt
  exit /b 1
)
if not defined VULKAN_SDK (
  echo FAIL: VULKAN_SDK is not set; install the Vulkan SDK 1.4.357 or newer
  exit /b 1
)

rem The network's constants, from %UP%\windows\build\arch\rdna4.sh. The shaders are built with the same ones.
rem %UP%\linux\build\arch\rdna3.sh has the same ones and NR_ARCH_RDNA3=1, which this DLL decides at run time instead
rem (HostDevice::arch), so one DLL runs either supported architecture.
set "NR_DEFINES=/DNR_GEMM_WIDE_MT=64 /DNR_GEMM_WIDE_NT=256 /DNR_GEMM_PROJ_MT=32 /DNR_GEMM_PROJ_NT=128 /DNR_PROJW_MIN_TOKENS=768 /DNR_GEMM_REMAP_HOST=1 /DNR_FFWD_WGW=4 /DNR_FFWD_GMAJOR=1 /DNR_UPSVIEW_VEC=1 /DNR_REPACK_VEC=1 /DNR_WIDE_UPS_MASK=7 /DNR_PERSIST_DF=1 /DNR_DS_FUSE=15 /DNR_DECUPS_VEC=16 /DNR_DECQ_SMALL=1 /DNR_PERSIST_DS_MASK=7 /DNR_PERSIST_UPS_MASK=7 /DNR_REPACK_FOLD=1 /DNR_STRAG_PCT=25 /DNR_PERSIST_ONE_MASK=6 /DNR_NOISE_FIELD=1 /DNR_FFWD_FM2_MIN_TOKENS=2560 /DNR_POST_ALPHA=1 /DNR_TCHAIN_TILES=1"
set "CFLAGS=/nologo /std:c++20 /O2 /EHsc /MT /utf-8 /bigobj /W3 /wd4244 /wd4267 /wd4305 /wd4018 /DNOMINMAX /D_CRT_SECURE_NO_WARNINGS /DNDEBUG /DNR_INT4=1 /DNR_LEMMY_NATIVE_UI=1 /DNR_EMBEDDED_OWNER=1"
set "INCLUDES=/I "%VULKAN_SDK%\Include" /I "%UP%\windows\src\core" /I "OptiScaler\dlssnr\backend\mochizuki_runtime\compat" /I "OptiScaler\dlssnr\backend\lmxxf_runtime""

rem The core's pipeline creation goes through mz_interpose.cpp (the parallel prewarm and its manifest): these six
rem entry points are renamed for nr_runtime.cpp alone, which calls them directly, never through vkGetDeviceProcAddr.
set "MZI=/DvkCreateComputePipelines=mzi_vkCreateComputePipelines /DvkCreateShaderModule=mzi_vkCreateShaderModule /DvkCreateDescriptorSetLayout=mzi_vkCreateDescriptorSetLayout /DvkCreatePipelineLayout=mzi_vkCreatePipelineLayout /DvkCreatePipelineCache=mzi_vkCreatePipelineCache /DvkDestroyPipelineCache=mzi_vkDestroyPipelineCache"

set "GLSLANG=%UP%\toolchain\glslang"
if not exist "%GLSLANG%\bin\glslang.exe" (
  if not exist "%UP%\toolchain" mkdir "%UP%\toolchain"
  python -c "import hashlib,io,urllib.request,zipfile; b=urllib.request.urlopen('https://github.com/KhronosGroup/glslang/releases/download/16.5.0/glslang-16.5.0-windows-x86_64-release.zip').read(); assert hashlib.sha256(b).hexdigest()=='06b71298b750268c127f2ee7ae0ef7525e2068120c6c8a3a08b2f58ca6f325ce', 'glslang checksum mismatch'; zipfile.ZipFile(io.BytesIO(b)).extractall(r'%GLSLANG%')" || goto fail
)
rem The RDNA3 network's layout probes (mz_rdna3.cpp), embedded as SPIR-V arrays.
set "PROBE=OptiScaler\dlssnr\backend\mochizuki_runtime\rdna3_probe"
if not exist "%OBJ%\rdna3_probe" mkdir "%OBJ%\rdna3_probe"
for %%s in (acc32 acc16 fraga fragb halves kswap) do "%GLSLANG%\bin\glslang.exe" --target-env vulkan1.3 --vn mzr3_probe_%%s -o "%OBJ%\rdna3_probe\%%s.h" "%PROBE%\%%s.comp" >nul || goto fail
rem v0.1.0 has no old private MZ_STAGE_DUMP/MZ_SEQ implementation; no unused helper shaders are embedded.
cl %CFLAGS% %NR_DEFINES% %MZI% %INCLUDES% /I "%OBJ%" /c "%UP%\windows\src\core\nr_runtime.cpp" /Fo"%OBJ%\nr_runtime.obj" || goto fail
cl %CFLAGS% %INCLUDES% /c "%UP%\windows\src\core\nr_native_plan.cpp" /Fo"%OBJ%\nr_native_plan.obj" || goto fail
rem Both upstream v0.1.0 composition stages surround the same network.
cl %CFLAGS% %INCLUDES% /c "%UP%\windows\src\core\nr_renodx.cpp" /Fo"%OBJ%\nr_renodx.obj" || goto fail
cl %CFLAGS% %INCLUDES% /c "%UP%\windows\src\core\nr_wilsjo2.cpp" /Fo"%OBJ%\nr_wilsjo2.obj" || goto fail
cl %CFLAGS% %INCLUDES% /c "OptiScaler\dlssnr\backend\mochizuki_runtime\mz_interpose.cpp" /Fo"%OBJ%\mz_interpose.obj" || goto fail
cl %CFLAGS% %INCLUDES% /DLMXXF_NR_RUNTIME_EXPORTS /c "OptiScaler\dlssnr\backend\mochizuki_runtime\MochizukiNrRuntime.cpp" /Fo"%OBJ%\MochizukiNrRuntime.obj" || goto fail
cl %CFLAGS% %INCLUDES% /I "%OBJ%\rdna3_probe" /c "OptiScaler\dlssnr\backend\mochizuki_runtime\mz_rdna3.cpp" /Fo"%OBJ%\mz_rdna3.obj" || goto fail
link /nologo /DLL /DEF:"OptiScaler\dlssnr\backend\mochizuki_runtime\MochizukiNrRuntime.def" /OUT:"%OUT%\MochizukiNrRuntime.dll" "%OBJ%\MochizukiNrRuntime.obj" "%OBJ%\mz_interpose.obj" "%OBJ%\mz_rdna3.obj" "%OBJ%\nr_runtime.obj" "%OBJ%\nr_native_plan.obj" "%OBJ%\nr_renodx.obj" "%OBJ%\nr_wilsjo2.obj" "%VULKAN_SDK%\Lib\vulkan-1.lib" d3d12.lib shell32.lib || goto fail

rem This command does not generate or copy a partial shader/model payload.
rem Use packaging\v110\build.py with its pinned source and asset provenance for a complete installable package.

echo BUILD_OK %OUT%\MochizukiNrRuntime.dll
exit /b 0

:fail
echo FAIL: MochizukiNrRuntime build failed
exit /b 1
