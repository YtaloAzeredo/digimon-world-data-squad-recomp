cmake_minimum_required(VERSION 3.20)
project(dwds_recomp C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

set(DWDS_GENERATED "${CMAKE_CURRENT_SOURCE_DIR}/build/generated" CACHE PATH "C++ gerado do SLUS_215.98")
if(NOT EXISTS "${DWDS_GENERATED}/table.cpp")
    message(FATAL_ERROR "falta o C++ gerado em ${DWDS_GENERATED}: rode ./dwds regen --explore")
endif()

set(DWDS_TOOLKIT "${CMAKE_CURRENT_SOURCE_DIR}/thirdparty/ps2-web-recomp")
set(DWDS_PORT "${CMAKE_CURRENT_SOURCE_DIR}/thirdparty/dwds-port")
set(PS2_GENERATED "${DWDS_GENERATED}" CACHE PATH "" FORCE)
add_subdirectory("${DWDS_TOOLKIT}" toolkit EXCLUDE_FROM_ALL)

find_package(SDL2 REQUIRED)
file(GLOB DWDS_HOOKS CONFIGURE_DEPENDS "${DWDS_PORT}/src/hooks/*.cpp" "${DWDS_PORT}/src/hooks/*.c")

add_executable(dwds_recomp "${DWDS_TOOLKIT}/host/main.cpp" "${DWDS_TOOLKIT}/host/window.cpp" ${DWDS_HOOKS})
target_include_directories(dwds_recomp PRIVATE "${DWDS_TOOLKIT}/host")
target_compile_definitions(dwds_recomp PRIVATE PS2_WINDOW SDL_MAIN_HANDLED)
target_link_libraries(dwds_recomp PRIVATE ps2game ps2runtime SDL2::SDL2)
