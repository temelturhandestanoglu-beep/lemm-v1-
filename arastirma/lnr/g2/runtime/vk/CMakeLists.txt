cmake_minimum_required(VERSION 3.18)
project(G2Compute LANGUAGES CXX)
find_package(Vulkan REQUIRED)
find_program(GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)

add_executable(g2vk main.cpp)
target_compile_features(g2vk PRIVATE cxx_std_17)
target_link_libraries(g2vk PRIVATE Vulkan::Vulkan)
target_include_directories(g2vk PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")

function(g2_shader name source)
  set(bin "${CMAKE_CURRENT_BINARY_DIR}/${name}")
  add_custom_command(OUTPUT "${bin}.inc"
    COMMAND "${GLSLANG}" -V --target-env vulkan1.2 ${ARGN}
            "${CMAKE_CURRENT_SOURCE_DIR}/${source}" -o "${bin}.spv"
    COMMAND "${CMAKE_COMMAND}" "-Dbin=${bin}" "-Dname=${name}" -P "${CMAKE_CURRENT_SOURCE_DIR}/embed.cmake"
    DEPENDS "${source}" embed.cmake VERBATIM)
  target_sources(g2vk PRIVATE "${bin}.inc")
endfunction()
g2_shader(net32 convolve.comp)
g2_shader(net16 convolve.comp -DHALF=1)
g2_shader(compose compose.comp)
g2_shader(gate32 gate.comp)
g2_shader(gate16 gate.comp -DHALF=1)
