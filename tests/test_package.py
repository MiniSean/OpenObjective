import importlib

import pytest


@pytest.mark.parametrize(
    "module",
    ["openobjective", "openobjective.models", "openobjective.interfaces"],
)
def test_module_imports(module):
    importlib.import_module(module)
