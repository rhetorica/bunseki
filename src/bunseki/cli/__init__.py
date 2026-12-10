"""The `bunseki` command. `bunseki -h` lists everything; each command's -h says more."""

from __future__ import annotations

import argparse
import os
import sys
import traceback

from .. import __version__
from .. import config as config_mod
from ..api import ApiError, Down
from . import act, find, hear, lifecycle, low, lsltest, make, money, see, viewer
from .common import Ctx, Fail, in_session, stdout_utf8
from .. import mcp_server

GROUPS = [
    ("lifecycle", lifecycle), ("viewer", viewer), ("seeing", see), ("hearing", hear), ("acting", act), ("finding", find),
    ("making", make), ("testing", lsltest), ("money", money), ("low level", low), ("mcp", mcp_server),
]


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="bunseki", description="Drive an avatar in Second Life (or another grid) through a LEAP-enabled viewer.")
    ap.add_argument("--config", help="config file (default: $BUNSEKI_CONFIG, else BUNSEKI_HOME/config.toml; BUNSEKI_HOME "
                                     "default ~/Bunseki)")
    ap.add_argument("--version", action="version", version=f"bunseki {__version__}")
    sub = ap.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for _, mod in GROUPS:
        mod.register(sub)
    return ap


PERSON_COMMANDS = {"init", "login", "uninstall", "viewer"}


def persons_command(args) -> str | None:
    """The person's commands, which `bunseki` refuses inside the agent's sessions (BUNSEKI_SESSION set), whatever the
    harness allows: setting the install up, and anything that widens what the agent can do."""
    cmd = args.command
    if cmd in PERSON_COMMANDS:
        return f"bunseki {cmd}"
    if cmd == "selfcheck" and args.reset:
        return "bunseki selfcheck --reset"
    if args.config and config_mod.config_path(args.config) != config_mod.config_path(None):
        return "--config"   # another install's config, with other caps; the session's own is fine
    return None


def main(argv=None) -> int:
    stdout_utf8()
    args = parser().parse_args(argv)
    if in_session() and (what := persons_command(args)):
        print(f"error: `{what}` is for the person who runs Bunseki, and refused in the agent's sessions "
              "(BUNSEKI_SESSION is set)", file=sys.stderr)
        return 1
    if in_session() and (why := config_mod.session_config_problem(os.environ["BUNSEKI_SESSION"],
                                                                   config_mod.config_path(args.config))):
        print(f"error: {why}", file=sys.stderr)
        return 1
    ctx = Ctx(args)
    try:
        args.fn(ctx, args)
    except Fail as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except Down as e:
        print(f"error: {e}; `bunseki up` starts it", file=sys.stderr)
        return 1
    except ApiError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception as e:   # one line for a model to read; the traceback on request
        print(f"error: {expected_error(e) or f'{type(e).__name__}: {e} (unexpected: a bug in bunseki?)'}",
              file=sys.stderr)
        if os.environ.get("BUNSEKI_DEBUG"):
            traceback.print_exc()
        elif not expected_error(e):
            print("(BUNSEKI_DEBUG=1 shows the traceback)", file=sys.stderr)
        return 1
    return 0


def expected_error(e: Exception) -> str | None:
    """Failures that come from what was asked rather than from bunseki: missing files, unreadable values."""
    if isinstance(e, FileNotFoundError):
        return f"no such file: {e.filename}"
    if isinstance(e, IsADirectoryError):
        return f"that's a folder, not a file: {e.filename}"
    if isinstance(e, PermissionError):
        return f"not allowed to read or write {e.filename}"
    if isinstance(e, OSError) and e.filename:
        return f"{e.strerror or e}: {e.filename}"
    if isinstance(e, UnicodeDecodeError):
        return f"not a text file (UTF-8): {e.reason}"
    if isinstance(e, ValueError):
        return f"bad value: {e}"
    return None
