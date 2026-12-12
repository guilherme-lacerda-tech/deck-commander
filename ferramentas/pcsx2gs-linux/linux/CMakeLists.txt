cmake_minimum_required(VERSION 3.21)
project(pcsx2gs_linux LANGUAGES C CXX)
# Porte para Linux/Vulkan da ponte pcsx2gs do PS2Recomp-Fixer (GPL-3): o GS de placa do PCSX2 como biblioteca do motor.
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(P "$ENV{HOME}/native/ext/pcsx2")
set(C "${CMAKE_CURRENT_SOURCE_DIR}/../compat")

add_library(pcsx2_flags INTERFACE)
target_compile_definitions(pcsx2_flags INTERFACE _M_X86=1 ENABLE_VULKAN=1 X11_API=1 WAYLAND_API=1
    IMGUI_USER_CONFIG="pcsx2gs_imconfig.h" VMA_STATIC_VULKAN_FUNCTIONS=0 VMA_DYNAMIC_VULKAN_FUNCTIONS=1)
target_compile_options(pcsx2_flags INTERFACE -msse4.1 -mavx -mavx2 -mbmi -mbmi2 -mfma -fno-strict-aliasing -fno-semantic-interposition -fvisibility=hidden -w
    $<$<COMPILE_LANGUAGE:CXX>:-fpermissive>)
target_include_directories(pcsx2_flags INTERFACE "${P}" "${P}/pcsx2" "${C}" "${CMAKE_CURRENT_SOURCE_DIR}/../include"
    "${P}/3rdparty/fmt/include" "${P}/3rdparty/imgui/include" "${P}/3rdparty/xbyak" "${P}/3rdparty/fast_float/include"
    "${P}/3rdparty/cpuinfo/include" "${P}/3rdparty/include" "${P}/3rdparty/vulkan/include" "${P}/3rdparty/simpleini/include" /usr/include/dbus-1.0 /usr/lib/dbus-1.0/include)

add_library(pcsx2_fmt STATIC "${P}/3rdparty/fmt/src/format.cc" "${P}/3rdparty/fmt/src/os.cc")
target_link_libraries(pcsx2_fmt PRIVATE pcsx2_flags)
add_library(pcsx2_imgui STATIC "${P}/3rdparty/imgui/src/imgui.cpp" "${P}/3rdparty/imgui/src/imgui_draw.cpp"
    "${P}/3rdparty/imgui/src/imgui_tables.cpp" "${P}/3rdparty/imgui/src/imgui_widgets.cpp" "${P}/3rdparty/imgui/src/imgui_stdlib.cpp")
target_link_libraries(pcsx2_imgui PRIVATE pcsx2_flags)
set(CPUINFO_BUILD_TOOLS OFF CACHE BOOL "" FORCE)
set(CPUINFO_BUILD_UNIT_TESTS OFF CACHE BOOL "" FORCE)
set(CPUINFO_BUILD_MOCK_TESTS OFF CACHE BOOL "" FORCE)
set(CPUINFO_BUILD_BENCHMARKS OFF CACHE BOOL "" FORCE)
set(CPUINFO_BUILD_PKG_CONFIG OFF CACHE BOOL "" FORCE)
set(CPUINFO_LIBRARY_TYPE static CACHE STRING "" FORCE)
add_subdirectory("${P}/3rdparty/cpuinfo" "${CMAKE_CURRENT_BINARY_DIR}/cpuinfo" EXCLUDE_FROM_ALL)

set(COMMON_SOURCES AlignedMalloc.cpp Assertions.cpp Console.cpp DynamicLibrary.cpp Error.cpp FileSystem.cpp HostSys.cpp
    MemorySettingsInterface.cpp MD5Digest.cpp Perf.cpp ProgressCallback.cpp ReadbackSpinManager.cpp Semaphore.cpp
    SettingsWrapper.cpp SmallString.cpp StringUtil.cpp TextureDecompress.cpp Timer.cpp WindowInfo.cpp
    Linux/LnxHostSys.cpp Linux/LnxThreads.cpp Linux/LnxMisc.cpp)
list(TRANSFORM COMMON_SOURCES PREPEND "${P}/common/")
add_library(pcsx2_common STATIC ${COMMON_SOURCES})
target_link_libraries(pcsx2_common PRIVATE pcsx2_flags cpuinfo)

set(GS_SOURCES GS/GS.cpp GS/GSClut.cpp GS/GSDrawingContext.cpp GS/GSDrawingEnvironment.cpp GS/GSLocalMemory.cpp
    GS/GSPerfMon.cpp GS/GSRingHeap.cpp GS/GSState.cpp GS/GSTables.cpp GS/GSUtil.cpp GS/GSVector.cpp GS/MultiISA.cpp
    GS/Renderers/Common/GSDevice.cpp GS/Renderers/Common/GSDirtyRect.cpp GS/Renderers/Common/GSFunctionMap.cpp
    GS/Renderers/Common/GSRenderer.cpp GS/Renderers/Common/GSTexture.cpp GS/Renderers/Common/GSVertexTrace.cpp
    GS/Renderers/Null/GSRendererNull.cpp GS/Renderers/HW/GSHwHack.cpp GS/Renderers/HW/GSRendererHW.cpp
    GS/Renderers/HW/GSTextureCache.cpp GS/Renderers/SW/GSTextureCacheSW.cpp
    GS/GSBlock.cpp GS/GSLocalMemoryMultiISA.cpp GS/GSXXH.cpp GS/Renderers/Common/GSVertexTraceFMM.cpp
    GS/Renderers/HW/GSRendererHWMultiISA.cpp GS/Renderers/SW/GSDrawScanline.cpp GS/Renderers/SW/GSRasterizer.cpp
    GS/Renderers/SW/GSRendererSW.cpp GS/Renderers/SW/GSDrawScanlineCodeGenerator.all.cpp
    GS/Renderers/SW/GSSetupPrimCodeGenerator.all.cpp GS/Renderers/HW/GSTextureReplacements.cpp
    GS/Renderers/Vulkan/GSDeviceVK.cpp GS/Renderers/Vulkan/GSTextureVK.cpp GS/Renderers/Vulkan/vk_mem_alloc.cpp
    GS/Renderers/Vulkan/VKBuilders.cpp GS/Renderers/Vulkan/VKLoader.cpp GS/Renderers/Vulkan/VKShaderCache.cpp
    GS/Renderers/Vulkan/VKStreamBuffer.cpp GS/Renderers/Vulkan/VKSwapChain.cpp)
list(TRANSFORM GS_SOURCES PREPEND "${P}/pcsx2/")
list(APPEND GS_SOURCES "${P}/pcsx2/GS/Renderers/HW/GSTextureReplacementLoaders.cpp")
add_library(pcsx2_gs STATIC ${GS_SOURCES})
target_link_libraries(pcsx2_gs PRIVATE pcsx2_flags)
target_link_libraries(pcsx2_gs PUBLIC pcsx2_common pcsx2_fmt pcsx2_imgui cpuinfo png jpeg webp zstd lz4 dbus-1 X11 Xi Xrandr dl pthread)

add_library(pcsx2_gs_host STATIC ${C}/HostStubs.cpp ${C}/Pcsx2ConfigGS.cpp)
target_link_libraries(pcsx2_gs_host PRIVATE pcsx2_flags)
add_library(pcsx2gs SHARED src/pcsx2gs_linux.cpp src/linux_stubs.cpp)
target_link_libraries(pcsx2gs PRIVATE pcsx2_flags pcsx2_gs pcsx2_gs_host)
target_link_options(pcsx2gs PRIVATE -Wl,--no-undefined)
add_executable(pgs_replay src/pgs_replay.cpp)
target_include_directories(pgs_replay PRIVATE src)
target_link_libraries(pgs_replay PRIVATE pcsx2gs X11)
