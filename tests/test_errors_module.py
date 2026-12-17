"""The exception classes live in `emode.errors`, below `codec` and `types` (#253).

`codec` is the bottom layer of the wire, and `types` imports it, so the errors
`codec` raises cannot live in `types`. Moving them did not change where callers
import them from, or how a reply carries them.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from emode import errors
from emode import types as wire_types

# Every error class defined in `errors`, found by scanning the module rather than
# read from `__all__`, so a new error left out of `__all__` is checked too.
NAMES = sorted(
    name
    for name, value in vars(errors).items()
    if isinstance(value, type)
    and issubclass(value, errors.EModeError)
    and value.__module__ == errors.__name__
)
PACKAGE = Path(wire_types.__file__).parent


def test_the_codec_loads_without_types() -> None:
    # The package's __init__ imports everything, so the check stands the package up
    # empty and imports the codec alone.
    script = (
        "import sys, types\n"
        f"package = types.ModuleType('emode'); package.__path__ = [{str(PACKAGE)!r}]\n"
        "sys.modules['emode'] = package\n"
        "import emode.codec\n"
        "assert 'emode.types' not in sys.modules, sorted(m for m in sys.modules if m.startswith('emode'))\n"
    )
    subprocess.run([sys.executable, "-c", script], check=True)


@pytest.mark.parametrize("name", NAMES)
def test_each_error_is_one_class_under_every_import_path(name: str) -> None:
    cls = getattr(errors, name)
    assert getattr(wire_types, name) is cls
    assert wire_types.get_type(name) is cls


def test_the_scan_finds_the_errors() -> None:
    # Guards the scan itself: an empty list would pass every test above.
    assert {"EModeError", "LicenseError", "WireTypeError"} <= set(NAMES)


def _class_named(name: str, module: str) -> type:
    return type(name, (), {"__module__": module})


def test_a_reloaded_module_registers_its_classes_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # `importlib.reload` (Jupyter's autoreload, say) defines each class again, under
    # the same module and name, and the registry lives on in `errors`.
    monkeypatch.setattr(errors, "_TYPE_REGISTRY", {})
    errors.register_type(_class_named("Probe", "emode.probe"))
    again = errors.register_type(_class_named("Probe", "emode.probe"))
    assert errors.get_type("Probe") is again


def test_two_classes_cannot_share_a_wire_tag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(errors, "_TYPE_REGISTRY", {})
    errors.register_type(_class_named("Probe", "emode.probe"))
    with pytest.raises(ValueError, match="Probe already registered"):
        errors.register_type(_class_named("Probe", "emode.elsewhere"))
