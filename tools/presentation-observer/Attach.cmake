# Configure the official PresentMon repository as the top-level project. Its
# vcpkg/toolchain setup must run before project(), so adding it as an ordinary
# subdirectory of a new outer project is not equivalent.
if(NOT CMAKE_PROJECT_NAME STREQUAL "PresentMon")
    message(FATAL_ERROR "Bu ekleme yalnız sabitlenmiş PresentMon projesiyle kullanılabilir.")
endif()
get_property(_observer_registered GLOBAL PROPERTY LEMMYLEVNI_OBSERVER_REGISTERED)
if(NOT _observer_registered)
    set_property(GLOBAL PROPERTY LEMMYLEVNI_OBSERVER_REGISTERED TRUE)
    function(lemmylevni_add_presentation_observer)
        add_subdirectory("${CMAKE_CURRENT_FUNCTION_LIST_DIR}" "${CMAKE_BINARY_DIR}/lemmylevni-observer")
    endfunction()
    # PresentData and its transitive dependencies exist at the end of the
    # upstream top-level directory. No upstream source file is patched.
    cmake_language(DEFER DIRECTORY "${CMAKE_SOURCE_DIR}" CALL lemmylevni_add_presentation_observer)
endif()
