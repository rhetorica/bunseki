"""[features]: what a test harness doesn't need is off by default, refused by the daemon while off, and left out of
the MCP server's tools."""

from __future__ import annotations

import pytest

from bunseki import config as config_mod
from bunseki.cli import main
from bunseki.policy import FEATURE_OPS, Caps, Ledger, Policy, ViewerState

from conftest import write_config

IN = ViewerState(logged_in=True, notifications={})


def test_features_are_off_by_default(home):
    cfg = config_mod.load(config_mod.write_template(home / "config.toml", name="Test Avatar"))
    assert cfg.features.off() == set(vars(config_mod.Features()))
    assert set(FEATURE_OPS) <= cfg.features.off()   # every switch the daemon knows has a config key


def test_unknown_feature_keys_are_refused(home):
    cfg = write_config(home)
    cfg.path.write_text(cfg.path.read_text(encoding="utf-8").replace("[features]", "[features]\nfriends = true"),
                        encoding="utf-8")
    with pytest.raises(config_mod.ConfigError, match="friends"):
        config_mod.load(cfg.path)


@pytest.mark.parametrize("feature,pump,op", [(f, p, o) for f, ops in FEATURE_OPS.items() for p, o in sorted(ops)])
def test_a_feature_switched_off_is_refused(tmp_path, feature, pump, op):
    off = Policy(Caps(), Ledger(tmp_path / "off.json"), features_off=[feature])
    v = off.check(pump, {"op": op}, IN)
    assert not v.ok and v.rule == "features" and f"features.{feature}" in v.reason
    on = Policy(Caps(), Ledger(tmp_path / "on.json"))
    assert on.check(pump, {"op": op}, IN).rule != "features"


def test_the_rest_passes_with_every_feature_off(tmp_path):
    p = Policy(Caps(), Ledger(tmp_path / "l.json"), features_off=list(FEATURE_OPS))
    assert p.check("IbashoIM", {"op": "hangUp"}, IN).ok          # leaving a call is always allowed
    assert p.check("IbashoAgent", {"op": "people"}, IN).ok


def test_places_cli_refuses_while_off(home, capsys):
    cfg = write_config(home, features=[], grid="secondlife")
    assert main(["--config", str(cfg.path), "places", "sandbox"]) == 1
    assert "features.places" in capsys.readouterr().err


async def test_mcp_leaves_out_the_tools_of_features_switched_off(home):
    pytest.importorskip("mcp")
    from mcp import Client

    from bunseki.mcp_server import build, features_off_for
    cfg = write_config(home, features=["places"])
    assert features_off_for(str(cfg.path)) == {"profile", "friendship", "calls", "mcpl"}
    async with Client(build(str(cfg.path))) as c:
        names = {t.name for t in (await c.list_tools()).tools}
    assert "places" in names and "hangup" in names
    assert not names & {"set_profile", "friend", "call", "answer"}


def test_mcpl_switched_off_serves_plain_mcp(home):
    pytest.importorskip("mcp")
    from mcpl_host import Host
    cfg = write_config(home, features=[])
    with Host(cfg.path) as h:
        r = h.start()   # the host offers MCPL; the server answers as a plain MCP server
        assert "mcpl" not in (r["capabilities"].get("experimental") or {})
        assert "wait_events" in h.tool_names()
