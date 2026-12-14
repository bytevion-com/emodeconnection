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
from typing import Any, Dict, List, Optional, Tuple

import pytest

from emode.ui.figure import PlotOptions
from emode.ui.server import UIServer, stale_selections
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


def _server() -> Tuple[UIServer, List[Dict[str, Any]]]:
    registry = ViewRegistry()
    registry.add(zx_view(), dict(ARGUMENTS), PlotOptions(), (1200, 750))
    fetched: List[Dict[str, Any]] = []

    def fetch(view: Any, args: Dict[str, Any], pixels: Tuple[int, int]) -> Any:
        fetched.append(dict(args))
        return zx_view()

    return UIServer(registry, fetch).start(), fetched


def _sent(controls: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """What EMode is asked for when the tab posts `controls` to the plot, None when nothing is."""
    server, fetched = _server()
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


def test_a_plane_change_clears_the_data_and_part() -> None:
    sent = _sent({"plane": "x-y"})
    assert sent["plane"] == "x-y"
    assert sent.get("component") is None and sent.get("plot_function") is None
    assert sent["mode"] == "1, TM" and sent["port"] == "left"


def test_a_port_change_clears_the_mode() -> None:
    sent = _sent({"port": "right"})
    assert sent["port"] == "right" and sent.get("mode") is None
    assert sent["component"] == "Outline"


def test_a_data_change_clears_the_part() -> None:
    sent = _sent({"component": "Index"})
    assert sent["component"] == "Index" and sent.get("plot_function") is None
    assert sent["mode"] == "1, TM"


def test_a_profile_change_clears_the_mode_data_and_part() -> None:
    sent = _sent({"profile": "pump_mode"})
    for name in ("mode", "component", "plot_function"):
        assert sent.get(name) is None, name


def test_a_change_that_sets_a_dependent_keeps_it() -> None:
    sent = _sent({"plane": "x-y", "component": "Ex"})
    assert sent["component"] == "Ex" and sent.get("plot_function") is None


def test_an_unrelated_change_keeps_every_selection() -> None:
    sent = _sent({"normalization": "vector"})
    for name in ("component", "plot_function", "mode", "port"):
        assert sent[name] == ARGUMENTS[name], name


def test_choosing_the_same_value_again_clears_nothing() -> None:
    """Nothing changed, so EMode is not asked again and the plot keeps its selections."""
    assert _sent({"plane": "z-x"}) is None


@pytest.mark.parametrize(
    "changed, cleared",
    [
        ({"plane"}, {"component", "plot_function"}),
        ({"port"}, {"mode"}),
        ({"wavelength"}, {"mode"}),
        ({"profile"}, {"mode", "component", "plot_function"}),
        ({"component"}, {"plot_function"}),
        ({"normalization"}, set()),
        ({"plane", "port"}, {"component", "plot_function", "mode"}),
    ],
)
def test_stale_selections(changed: set, cleared: set) -> None:
    assert stale_selections(changed) == cleared
