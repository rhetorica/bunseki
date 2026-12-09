"""What ages out, what's capped, and what stays out of pictures."""

from __future__ import annotations

import datetime as dt
import os
import sys
import time

import psutil

from bunseki import procs
from bunseki.cli import main

from conftest import write_config


def later() -> float:
    return time.time() + 60   # a cutoff that makes everything written so far old


def test_spawned_output_starts_afresh_past_its_cap(tmp_path, monkeypatch):
    out = tmp_path / "x.out"
    out.write_bytes(b"x" * 100)
    monkeypatch.setattr(procs, "OUT_MAX", 50)
    pid = procs.spawn([sys.executable, "-c", "print('fresh')"], out)
    try:
        psutil.Process(pid).wait(20)
    except psutil.NoSuchProcess:
        pass
    assert out.read_bytes().strip() == b"fresh"


def test_shot_leaves_the_ui_out_unless_asked(home, monkeypatch, capsys):
    from bunseki.cli import see
    cfg = write_config(home)
    asked = []
    monkeypatch.setattr(see, "take_shot", lambda ctx, noui=False, max_w=1280: asked.append(noui) or "x.png")
    assert main(["--config", str(cfg.path), "shot"]) == 0
    assert main(["--config", str(cfg.path), "shot", "--ui"]) == 0
    assert asked == [True, False]
