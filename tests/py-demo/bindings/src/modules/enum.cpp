#include "modules.h"

#include <demo/sublibA/ConsoleColors.h>

#if PYBIND11_VERSION_AT_LEAST(3,0)
#    include <pybind11/native_enum.h>
#endif

#if PYBIND11_VERSION_AT_LEAST(3,0)
namespace {
enum class NativeColor : int {
    Red = 1,
    Blue = 2,
    Undocumented = 3,
};
} // namespace
#endif

void bind_enum_module(py::module&&m) {

    py::enum_<demo::sublibA::ConsoleForegroundColor>(m, "ConsoleForegroundColor")
        .value("Green", demo::sublibA::ConsoleForegroundColor::Green, "Green color")
        .value("Yellow", demo::sublibA::ConsoleForegroundColor::Yellow, "Yellow color")
        .value("Blue", demo::sublibA::ConsoleForegroundColor::Blue, "Blue color")
        .value("Magenta", demo::sublibA::ConsoleForegroundColor::Magenta, "Magenta color")
        .value("None_", demo::sublibA::ConsoleForegroundColor::None_, "No color")
        .export_values();

    m.def(
        "accept_defaulted_enum",
        [](const demo::sublibA::ConsoleForegroundColor &color) {},
        py::arg("color") = demo::sublibA::ConsoleForegroundColor::None_);

#if PYBIND11_VERSION_AT_LEAST(3,0)
    py::native_enum<NativeColor>(m, "NativeColor", "enum.IntEnum", "Native colors")
        .value("Red", NativeColor::Red, "Red color")
        .value("Blue", NativeColor::Blue, "Blue color")
        .value("RedAlias", NativeColor::Red)
        .value("Undocumented", NativeColor::Undocumented)
        .finalize();
    m.attr("NativeRed") = m.attr("NativeColor").attr("Red");
    m.attr("NativeBlue") = m.attr("NativeColor").attr("Blue");
#endif
}
