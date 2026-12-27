#include "modules.h"

#include <optional>
#include <pybind11/stl.h>
#include <string>
#include <variant>
#include <vector>

// https://github.com/pybind/pybind11-stubgen/issues/241
// Classes sharing a name with a member of `typing`
namespace {
struct Sequence {
    explicit Sequence(const std::string &) {}
};
struct Union {
    explicit Union(const Sequence &) {}
};
struct List {};
} // namespace

void bind_shadowed_typing_module(py::module &&m) {
    py::class_<Sequence>(m, "Sequence").def(py::init<const std::string &>());
    py::class_<Union>(m, "Union").def(py::init<const Sequence &>());
    py::class_<List>(m, "List").def(py::init<>());

    m.def("accept_list", [](const List &) {});
    m.def("get_sequence", [] { return Sequence(""); });

    // Local classes nested in annotations that pybind11 generates itself
    m.def("get_list_of_sequence", [] { return std::vector<Sequence>{}; });
    m.def("get_optional_list", [] { return std::optional<List>{}; });
    m.def("get_sequence_or_union",
          [] { return std::variant<Sequence, Union>{Sequence("")}; });
}
