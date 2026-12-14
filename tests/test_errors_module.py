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
from emode.types import _TYPE_REGISTRY

NAMES = [
    "EModeError", "WireTypeError", "ArgumentError", "EPHKeyError", "FileError",
    "LicenseError", "ShapeError", "NameError", "NotImplementedError",
]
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
    assert _TYPE_REGISTRY[name] is cls


@pytest.mark.parametrize("name", [*NAMES, "LicenseType"])
def test_a_pickle_still_names_emode_types(name: str) -> None:
    # A client older than the move has no `emode.errors` to unpickle from.
    assert getattr(errors, name).__module__ == "emode.types"
