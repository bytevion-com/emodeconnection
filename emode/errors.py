"""The exceptions EMode raises to the user, and the license type a `LicenseError` names.

This module imports nothing from the client, so `codec`, the bottom layer of
the wire, can import it at module level.
`types` re-exports each name and registers each class as a wire type, so
`emode.types.EModeError` is the same class as `emode.errors.EModeError`, and a
reply rebuilds an error by its `__data_type__` tag as before.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

__all__ = [
    "ArgumentError",
    "EModeError",
    "EPHKeyError",
    "FileError",
    "LicenseError",
    "LicenseType",
    "NameError",
    "NotImplementedError",
    "ShapeError",
    "WireTypeError",
]


class LicenseType(Enum):
    _2D = "2d"
    _3D = "3d"
    default = "default"
    # The time-limited session of the "Try EMode now" notebook. EMode grants
    # it to a demo account whichever type was asked for.
    demo = "demo"

    def to_dict(self):
        return {"__type__": "LicenseType", "value": self.value}

    def __str__(self):
        return self.value

    @classmethod
    def coerce(cls, value: Any) -> LicenseType | None:
        """A LicenseType from whichever form of one turned up.

        The server holds live members; the wire carries `to_dict()`'s
        `{"__type__": "LicenseType", "value": ...}`, and `reconstruct` does not
        rebuild it -- it only knows the `__data_type__` tag -- so the client
        side sees that dict. Normalizing at the one place a license type
        enters means holders have a single declared type to reason about
        rather than three: `LicenseError.__str__` had a branch for each and
        got both of them wrong.
        """
        if value is None or isinstance(value, cls):
            return value
        if isinstance(value, dict):
            value = value.get("value")
        try:
            return cls(value)
        except ValueError:
            return None


class EModeError(Exception):
    def __init__(self, msg: str = '', *args, **kwargs):
        super().__init__(msg, *args, **kwargs)
        self._custom_fields = []
        self.msg = msg

    def __setattr__(self, name: str, value: Any) -> None:
        if name != "_custom_fields":
            self._custom_fields.append(name)
        return super().__setattr__(name, value)

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "__data_type__": self.__class__.__name__,
        }
        for f in self._custom_fields:
            d[f] = getattr(self, f, None)

        return d

class WireTypeError(EModeError, TypeError):
    """A value the wire cannot carry (`codec.encode_value`).

    An `EModeError`, so the solver sends it back instead of dropping the reply,
    and a `TypeError`, as `json.dumps` raises for a value it cannot encode.
    """

    def __init__(self, msg: str):
        super().__init__(msg)
        self.msg = msg

    def __str__(self):
        return f"WireTypeError: {self.msg}"

class ArgumentError(EModeError):
    def __init__(self, msg: str, function: str | None, argument: str | None):
        super().__init__(msg)
        self.msg = msg
        self.function = function
        self.argument = argument

    def __str__(self):
        return f'ArgumentError: the argument: ({self.argument}) to function: ({self.function}) had error: "{self.msg}"'

class EPHKeyError(EModeError):
    def __init__(self, msg: str, filename: str, key: str):
        super().__init__(msg)
        self.msg = msg
        self.filename = filename
        self.key = key

    def __str__(self):
        return f'EPHKeyError: the key: ({self.key}) doesn\'t exist in the file: ({self.filename}), "{self.msg}"'

class FileError(EModeError):
    def __init__(self, msg: str, filename: str):
        super().__init__(msg)
        self.msg = msg
        self.filename = filename

    def __str__(self):
        return f'FileError: the file: "{self.filename}" had error: "{self.msg}"'

class LicenseError(EModeError):
    """A license or sign-in refusal.

    ``code`` says which, when EMode sends one: ``'login_required'`` (sign in
    first, the session stays open for the account page) or ``'refused'`` (the
    license manager refused the checkout for another reason). An EMode before
    1.0.9 sends none, and it is None.
    """

    def __init__(self, msg: str, license_type: Any, code: str | None = None):
        # Coerced here, so `self.license_type` is a LicenseType (or None) no
        # matter which side built this error -- the server passes a live
        # member, `reconstruct` passes the wire dict.
        license_type = LicenseType.coerce(license_type)
        super().__init__(msg, license_type)
        self.msg = msg
        self.license_type = license_type
        self.code = code

    def __str__(self):
        if self.license_type is None:
            # A session refused at launch has no current license to name.
            return f'LicenseError: {self.msg}'
        if self.license_type is LicenseType._3D:
            emLicense = 'EMode3D'
        elif self.license_type is LicenseType.demo:
            emLicense = 'EModeDEMO'
        else:
            emLicense = 'EMode2D'
        return f'LicenseError: current license: "{emLicense}", error msg: "{self.msg}"'

class ShapeError(EModeError):
    def __init__(self, msg: str, shape_name: str):
        super().__init__(msg)
        self.msg = msg
        self.shape_name = shape_name

    def __str__(self):
        return f'ShapeError: error: "{self.msg}" with shape: {self.shape_name}'

class NameError(EModeError):
    def __init__(self, msg: str, type: str, name: str):
        super().__init__(msg)
        self.msg = msg
        self.type = type
        self.name = name

    def __str__(self):
        return f'NameError: error: "{self.msg}" for type: {self.type} and name: {self.name}'

class NotImplementedError(EModeError):
    def __init__(self, msg: str):
        super().__init__(msg)
        self.msg = msg

    def __str__(self):
        return f"NotImplementedError: {self.msg}"
