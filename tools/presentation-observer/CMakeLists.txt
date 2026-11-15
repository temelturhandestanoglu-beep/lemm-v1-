cmake_minimum_required(VERSION 4.2.2)

if(NOT WIN32 OR NOT MSVC)
    message(FATAL_ERROR "Gözlemci Windows SDK ve Microsoft C++ araç zinciri gerektirir; build.ps1 yönergelerini kullanın.")
endif()
if(NOT TARGET pmon::present_data OR NOT TARGET pmon::build_options)
    message(FATAL_ERROR "Önce resmî PresentMon projesini Attach.cmake ile yapılandırın; bu dizin tek başına derlenmez.")
endif()
if(NOT PMON_BUILD_SCOPE STREQUAL "CONSOLE")
    message(FATAL_ERROR "Bu gözlemci için PMON_BUILD_SCOPE=CONSOLE kullanın.")
endif()

file(READ "${CMAKE_CURRENT_SOURCE_DIR}/upstream.lock.json" _observer_lock)
string(JSON _observer_revision GET "${_observer_lock}" commit)
find_package(Git REQUIRED)
execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${CMAKE_SOURCE_DIR}" rev-parse HEAD
                OUTPUT_VARIABLE _actual_revision OUTPUT_STRIP_TRAILING_WHITESPACE
                RESULT_VARIABLE _revision_status)
if(NOT _revision_status EQUAL 0 OR NOT _actual_revision STREQUAL _observer_revision)
    message(FATAL_ERROR "PresentMon kaynağı sabitlenmiş commit ile eşleşmiyor: ${_observer_revision}")
endif()
execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${CMAKE_SOURCE_DIR}" diff --quiet HEAD --
                CMakeLists.txt cmake PresentData IntelPresentMon/CommonUtilities vcpkg.json vcpkg-configuration.json
                RESULT_VARIABLE _source_modified)
if(NOT _source_modified EQUAL 0)
    message(FATAL_ERROR "PresentMon API veya derleme kaynakları değiştirilmiş; doğrulanmış temiz checkout gerekli.")
endif()

add_executable(LemmylevniPresentationObserver main.cpp PresentDataAdapter.h)
target_compile_features(LemmylevniPresentationObserver PRIVATE cxx_std_20)
target_include_directories(LemmylevniPresentationObserver PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../../OptiScaler")
target_compile_definitions(LemmylevniPresentationObserver PRIVATE
    UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN _WIN32_WINNT=0x0A00
    "LEMMYLEVNI_PRESENTMON_REVISION=\"${_observer_revision}\"")
target_compile_options(LemmylevniPresentationObserver PRIVATE /W4 /permissive- /utf-8)
target_link_libraries(LemmylevniPresentationObserver PRIVATE pmon::present_data pmon::build_options advapi32 bcrypt)
set_target_properties(LemmylevniPresentationObserver PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lemmylevni-observer/bin/$<CONFIG>"
    FOLDER "Lemmylevni")
add_custom_command(TARGET LemmylevniPresentationObserver POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different "${CMAKE_SOURCE_DIR}/LICENSE.txt"
            "$<TARGET_FILE_DIR:LemmylevniPresentationObserver>/PresentMon-LICENSE.txt"
    VERBATIM)
