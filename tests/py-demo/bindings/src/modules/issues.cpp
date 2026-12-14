#include "modules.h"

void bind_issues_module(py::module &&m) {
    {
        // https://github.com/sizmailov/pybind11-stubgen/issues/51
        m.def(
            "issue_51_catastrophic_regex", [](int *, int *) {}, R"docstring(

    Use-case:
        issue_51(os.get_handle_inheritable, os.set_handle_inheritable))docstring");
    }
    {
        // https://github.com/sizmailov/pybind11-stubgen/issues/73
        m.def(
            "issue_73_utf8_doc_chars",
            [] {},
            py::doc("Construct a Ramsete unicycle controller.\n"
                    "\n"
                    "Tuning parameter (b > 0 rad²/m²) for which larger values make\n"
                    "\n"
                    "convergence more aggressive like a proportional term.\n"
                    "Tuning parameter (0 rad⁻¹ < zeta < 1 rad⁻¹) for which larger\n"
                    "values provide more damping in response."));
    }
    {
        m.def("backslashes_should_be_escaped", [] {}, R"docstring(
            \brief A brief description of this function.

            A detailed description of this function.

            Here's some reStructuredText: :math:`x = [x, y, \theta]^T`
        )docstring");
    }
    {
        // https://github.com/sizmailov/pybind11-stubgen/issues/86
        auto cleanup_callback = []() { /* ... */ };
        m.attr("_cleanup") = py::capsule(cleanup_callback);
    }
    {
        // PR #256: CPython 3.13+ synthesizes __text_signature__ for METH_NOARGS.
        static PyMethodDef time_ns = {
            "time_ns", [](PyObject *, PyObject *) { return PyLong_FromUnsignedLongLong(0); },
            METH_NOARGS, "time_ns() -> int\n"};
        auto *func = PyCFunction_NewEx(&time_ns, nullptr, m.attr("__name__").ptr());
        if (!func) {
            throw py::error_already_set();
        }
        m.attr("time_ns") = py::reinterpret_steal<py::object>(func);
    }
    {
        // CPython exposes the first signature as __text_signature__
        // and leaves the remaining text in __doc__.
        auto identity = [](PyObject *, PyObject *value) {
            Py_INCREF(value);
            return value;
        };
        static PyMethodDef methods[] = {
            {"typed", identity, METH_O,
             "typed($module, value, /)\n--\n\ntyped(value: int, /) -> int"},
            {"prose", identity, METH_O,
             "prose($module, value, /)\n--\n\nReturn the given value."},
            {"invalid_return", identity, METH_O,
             "invalid_return($module, value, /)\n--\n\ninvalid_return(x) -> floating-point number"},
            {"invalid_args", identity, METH_O,
             "invalid_args($module, value, /)\n--\n\ninvalid_args([x]) -> int"},
            {"untyped", [](PyObject *, PyObject *args) { return PyLong_FromSsize_t(PyTuple_Size(args)); },
             METH_VARARGS, "untyped($module, value=None, /)\n--\n\nuntyped(x)"},
            {"overloaded", identity, METH_O,
             "overloaded($module, value, /)\n--\n\n"
             "overloaded(*args, **kwargs)\nOverloaded function.\n\n"
             "1. overloaded(value: int, /) -> int\n\n"
             "2. overloaded(value: str, /) -> str"},
            {nullptr, nullptr, 0, nullptr},
        };
        if (PyModule_AddFunctions(m.ptr(), methods) < 0) {
            throw py::error_already_set();
        }
    }
    {
        m.def("issue_274_docstring_leading_newline", [](){}, py::doc("\nThis is a docstring"));
    }
}
