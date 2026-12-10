"""Case files to LSL scripts, and the lint that keeps them to the avatar's own business.

Expression cases are batched into one script per VM: the header (lsl/lsltest_header.lsl), the file's globals, then
each case in a block of its own reporting `t_result("<n>", t_<type>((expr)))`, in order, then t_end(). Script
cases get the header and globals before their own text; compile cases are saved as written (or inside a
default state_entry, for statements).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib import resources

from .cases import Case, CaseFile
from .values import ENCODER

# Functions a test script may not call unless its case file's `allow` names them: they reach other people, the
# outside world or the land, or would remove the bench. (Scripted Agent Policy: no dealings with strangers.)
REFUSED = {
    "llSay": "public chat", "llShout": "public chat", "llWhisper": "public chat", "llRegionSay": "region-wide chat",
    "llRegionSayTo": "chat to someone", "llInstantMessage": "an IM", "llDialog": "a dialog to someone",
    "llTextBox": "a text box to someone", "llLoadURL": "a URL to someone", "llMapDestination": "a map to someone",
    "llEmail": "e-mail", "llHTTPRequest": "web requests", "llRequestURL": "a public URL",
    "llRequestSecureURL": "a public URL", "llGiveInventory": "giving", "llGiveInventoryList": "giving",
    "llGiveAgentInventory": "giving", "llGiveMoney": "paying", "llTransferLindenDollars": "paying",
    "llTeleportAgent": "teleporting someone", "llTeleportAgentGlobalCoords": "teleporting someone",
    "llTeleportAgentHome": "sending someone home", "llEjectFromLand": "ejecting someone",
    "llAddToLandBanList": "land access", "llAddToLandPassList": "land access", "llManageEstateAccess": "estate access",
    "llPushObject": "pushing", "llDamage": "damage", "llRequestPermissions": "permissions",
    "llRequestExperiencePermissions": "permissions", "llSensor": "sensing others", "llSensorRepeat": "sensing others",
    "llGetAgentList": "listing others", "llDie": "removing the bench", "llRemoteLoadScriptPin": "loading scripts",
    "llSetRemoteScriptAccessPin": "loading scripts", "llSetScriptState": "other scripts",
}

STRINGS = re.compile(r'"(?:\\.|[^"\\])*"')
COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
CALLS = re.compile(r"\bll[A-Z]\w*")
STATE = re.compile(r"\bdefault\s*\{")


class LintError(ValueError):
    pass


def lint(code: str, allow=()) -> list[str]:
    """The refused functions `code` names, outside strings and comments, that `allow` doesn't let through."""
    bare = STRINGS.sub('""', COMMENTS.sub(" ", code))
    found = dict.fromkeys(m.group(0) for m in CALLS.finditer(bare))
    return [f"{f} ({REFUSED[f]})" for f in found if f in REFUSED and f not in allow]


def has_state(code: str) -> bool:
    return bool(STATE.search(STRINGS.sub('""', COMMENTS.sub(" ", code))))


def check(cf: CaseFile):
    """Lint every case's text that will run; raises LintError naming them. Compile cases are saved stopped and never
    run, so they may name anything."""
    bad = []
    for text, where in [(cf.globals, "globals")] + [(c.setup + "\n" + c.code, c.ref) for c in cf.cases()
                                                     if c.kind != "compile"]:
        if refused := lint(text, cf.allow):
            bad.append(f"{where}: {', '.join(refused)}")
    if bad:
        raise LintError(f"{cf.path}: refused functions (name them in `allow` only if the test is safe):\n  "
                        + "\n  ".join(bad))


def header(run: str, pace: float = 0.0) -> str:
    text = resources.files("bunseki").joinpath("lsl/lsltest_header.lsl").read_text(encoding="utf-8")
    if not re.match(r"^[A-Za-z0-9.-]+$", run):
        raise ValueError(f"run id {run!r}")
    return text.replace("@RUN@", run).replace("@PACE@", f"llSleep({pace:g});" if pace > 0 else "")


@dataclass
class Script:
    run: str                 # the prefix its lines carry: BUNSEKI|t|<run>|
    kind: str                # expr, script, compile
    vm: str
    cases: list[Case]        # expr: in reporting order (results "0", "1"...); otherwise one
    source: str


def expr_script(run: str, vm: str, cases: list[Case], globals_: str = "", pace: float = 0.0) -> Script:
    body = []
    for i, c in enumerate(cases):
        line = f't_result("{i}", {ENCODER[c.type]}(({c.code})));'
        if c.setup:
            body.append("        {\n" + _indent(c.setup, 12) + "\n            " + line + "\n        }")
        else:
            body.append("        " + line)
    src = "\n".join([header(run, pace), _globals(globals_), "default\n{\n    state_entry()\n    {\n        t_ctx();",
                     *body, "        t_end();\n    }\n}\n"])
    return Script(run, "expr", vm, list(cases), src)


def script_script(run: str, vm: str, case: Case, globals_: str = "", pace: float = 0.0) -> Script:
    return Script(run, "script", vm, [case], "\n".join([header(run, pace), _globals(globals_), case.code, ""]))


def compile_script(run: str, vm: str, case: Case) -> Script:
    return compile_batch(run, vm, [case])


def compile_batch(run: str, vm: str, cases: list[Case]) -> Script:
    """One script checking that every snippet compiles: statements each in a function of their own (never called),
    event handlers together in the default state; a whole script stands alone."""
    if len(cases) == 1 and cases[0].wrap == "script":
        return Script(run, "compile", vm, list(cases), cases[0].code)
    funcs = [f"c{i}()\n{{\n{_indent(c.code, 4)}\n}}\n" for i, c in enumerate(cases) if c.wrap == "statements"]
    events = [_indent(c.code, 4) for c in cases if c.wrap == "event"]
    if any(c.wrap == "script" for c in cases):
        raise ValueError("a whole-script compile case can't share a script")
    if not any(re.match(r"\s*state_entry\s*\(", e) for e in events):
        events.insert(0, "    state_entry()\n    {\n    }")
    return Script(run, "compile", vm, list(cases), "".join(funcs) + "default\n{\n" + "\n".join(events) + "\n}\n")


def _globals(g: str) -> str:
    return ("// the case file's globals\n" + g.strip() + "\n") if g.strip() else ""


def _indent(s: str, n: int) -> str:
    return "\n".join((" " * n + line) if line.strip() else "" for line in s.strip().splitlines())
