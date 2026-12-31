cmake_minimum_required(VERSION 3.18)
project(LNRCompute LANGUAGES CXX)
find_package(Vulkan REQUIRED)
find_program(GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)

add_executable(lnrvk main.cpp)
target_compile_features(lnrvk PRIVATE cxx_std_17)
target_link_libraries(lnrvk PRIVATE Vulkan::Vulkan)
target_include_directories(lnrvk PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")

function(lnr_shader name source)
  set(bin "${CMAKE_CURRENT_BINARY_DIR}/${name}")
  add_custom_command(OUTPUT "${bin}.inc"
    COMMAND "${GLSLANG}" -V --target-env vulkan1.2 ${ARGN}
            "${CMAKE_CURRENT_SOURCE_DIR}/${source}" -o "${bin}.spv"
    COMMAND "${CMAKE_COMMAND}" "-Dbin=${bin}" "-Dname=${name}" -P "${CMAKE_CURRENT_SOURCE_DIR}/embed.cmake"
    DEPENDS "${source}" embed.cmake VERBATIM)
  target_sources(lnrvk PRIVATE "${bin}.inc")
endfunction()
lnr_shader(net32 net.comp)
lnr_shader(net16 net.comp -DHALF=1)
lnr_shader(compose compose.comp)
