"""A menu change clears the selections that depend on it, so EMode never gets one it would refuse (emode#2128).

EMode 1.0.9 refuses a port, mode, Data choice or part its menus do not offer,
instead of drawing the menu's first entry. The tab sends only the controls that
changed, merged into the plot's earlier arguments, so a selection made before a
plane, port, profile or Data change was sent again with it: Outline from a z-x
panel onto the x-y plane, a mode label onto a port that has other modes, `abs`
onto Index. A change to one of those menus now clears the selections that
depend on it, unless the same change sets them, and EMode picks its defaults.
"""

from __future__ import annotations

import http.client
import json
from typing import Any

import pytest

from emode.ui.figure import DATA_ARGUMENTS, PlotOptions
from emode.ui.server import (
    DEPENDENT_SELECTIONS,
    X_Y_DEPENDENT_SELECTIONS,
    Z_PANEL_DEPENDENT_SELECTIONS,
    UIServer,
    stale_selections,
)
from emode.ui.views import ViewRegistry

from plot_fixtures import zx_view

#: A solved device's z-x panel, as plot() and the tab leave it.
ARGUMENTS = {
    "plane": "z-x",
    "component": "Outline",
    "plot_function": "abs",
    "normalization": "component",
    "mode": "1, TM",
    "port": "left",
    "profile": None,
}

#: A solved profile's x-y plot, as the Profile menu leaves it.
PROFILE_XY = {
    "plane": "x-y",
    "profile": "single",
    "component": "Ex",
    "plot_function": "abs",
    "mode": "1, TM",
}


def _server(arguments: dict[str, Any]) -> tuple[UIServer, list[dict[str, Any]]]:
    registry = ViewRegistry()
    registry.add(zx_view(), dict(arguments), PlotOptions(), (1200, 750))
    fetched: list[dict[str, Any]] = []

    def fetch(view: Any, args: dict[str, Any], pixels: tuple[int, int]) -> Any:
        fetched.append(dict(args))
        return zx_view()

    return UIServer(registry, fetch).start(), fetched


def _sent(controls: dict[str, Any], arguments: dict[str, Any] = ARGUMENTS) -> dict[str, Any] | None:
    """What EMode is asked for when the tab posts `controls` to the plot, None when nothing is."""
    server, fetched = _server(arguments)
    try:
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        body = json.dumps({"controls": controls, "pixels": [1200, 750]}).encode()
        headers = {"Host": f"127.0.0.1:{server.port}", "X-EMode-Token": server.token, "Content-Type": "application/json"}
        conn.request("POST", "/api/views/p1/data", body=body, headers=headers)
        reply = json.loads(conn.getresponse().read())
        conn.close()
    finally:
        server.stop()
    assert "error" not in reply, reply
    return fetched[-1] if fetched else None


def test_a_plane_change_clears_the_data_part_and_position() -> None:
    sent = _sent({"plane": "x-y"}, {**ARGUMENTS, "slice_position": 0.8})
    assert sent["plane"] == "x-y"
    for name in ("component", "plot_function", "slice_position"):
        assert sent.get(name) is None, name
    assert sent["mode"] == "1, TM" and sent["port"] == "left"


def test_a_port_change_clears_the_mode() -> None:
    sent = _sent({"port": "right"})
    assert sent["port"] == "right" and sent.get("mode") is None
    assert sent["component"] == "Outline"


def test_a_wavelength_change_clears_the_mode() -> None:
    sent = _sent({"wavelength": 1.31})
    assert sent["wavelength"] == 1.31 and sent.get("mode") is None
    assert sent["component"] == "Outline" and sent["port"] == "left"


def test_a_data_change_clears_the_part() -> None:
    sent = _sent({"component": "Index"})
    assert sent["component"] == "Index" and sent.get("plot_function") is None
    assert sent["mode"] == "1, TM"


def test_a_profile_change_clears_the_mode_data_part_and_position() -> None:
    sent = _sent({"profile": "pair"}, {**PROFILE_XY, "slice_position": 3.0})
    assert sent["profile"] == "pair"
    for name in ("mode", "component", "plot_function", "slice_position"):
        assert sent.get(name) is None, name


def test_a_change_that_sets_a_dependent_keeps_it() -> None:
    sent = _sent({"plane": "x-y", "component": "Ex"})
    assert sent["component"] == "Ex" and sent.get("plot_function") is None


def test_an_unrelated_change_keeps_every_selection() -> None:
    sent = _sent({"normalization": "vector"})
    for name in ("component", "plot_function", "mode", "port"):
        assert sent[name] == ARGUMENTS[name], name


def test_a_z_plane_from_a_profiles_plot_draws_the_device() -> None:
    """A z panel names no profile, so the profile goes, and with it the selections it decided."""
    sent = _sent({"plane": "z-x"}, PROFILE_XY)
    assert sent["plane"] == "z-x"
    for name in ("profile", "mode", "component", "plot_function"):
        assert sent.get(name) is None, name


def test_a_z_plane_from_the_devices_plot_keeps_the_mode() -> None:
    """A profile that held no value changes nothing when it goes, so the mode it would decide stays."""
    sent = _sent({"plane": "z-y"})
    assert sent["plane"] == "z-y" and sent.get("profile") is None
    assert sent["mode"] == "1, TM" and sent["port"] == "left"


def test_moving_the_x_y_plots_z_clears_its_slice_position() -> None:
    """The x-y plane's z is `z_position`, which a stale `slice_position` would override."""
    device_xy = {"plane": "x-y", "component": "Ex", "slice_position": 3.0, "z_position": 1.0}
    sent = _sent({"z_position": 29}, device_xy)
    assert sent["z_position"] == 29 and sent.get("slice_position") is None


def test_moving_a_z_panels_cut_keeps_its_transverse_position() -> None:
    sent = _sent({"z_position": 29}, {**ARGUMENTS, "slice_position": 0.8, "z_position": 1.0})
    assert sent["z_position"] == 29 and sent["slice_position"] == 0.8


def test_two_changes_clear_what_either_decides() -> None:
    stale = stale_selections({"plane", "port"}, {**ARGUMENTS, "plane": "x-y", "port": "right"}, {"plane", "port"})
    assert stale == {"component", "plot_function", "slice_position", "mode"}


def test_every_selection_named_is_an_argument_emode_takes() -> None:
    tables = (DEPENDENT_SELECTIONS, Z_PANEL_DEPENDENT_SELECTIONS, X_Y_DEPENDENT_SELECTIONS)
    named = {name for table in tables for menu, names in table.items() for name in (menu, *names)}
    assert named <= set(DATA_ARGUMENTS), named - set(DATA_ARGUMENTS)
