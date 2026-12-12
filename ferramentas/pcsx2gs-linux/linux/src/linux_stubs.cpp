// Símbolos que o GS Vulkan usa e a ponte do Windows não tinha.
#include "Config.h"
#include "Host.h"
#include "BuildVersion.h"
#include <cstdarg>
#include <cstdio>
namespace BuildVersion { int GitTagHi = 2; int GitTagMid = 6; int GitTagLo = 3; }
std::optional<bool> Pcsx2Config::GSOptions::TriStateToOptionalBoolean(int value)
{
    return (value < 0) ? std::optional<bool>(std::nullopt) : std::optional<bool>((value != 0));
}
void Host::ReportFormattedErrorAsync(const std::string_view title, const char* format, ...)
{
    std::va_list ap; va_start(ap, format);
    std::fprintf(stderr, "[pcsx2-gs] %.*s: ", static_cast<int>(title.size()), title.data());
    std::vfprintf(stderr, format, ap); std::fputc(10, stderr);
    va_end(ap);
}
