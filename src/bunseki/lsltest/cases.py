"""Case files: what an SLdocs page claims, written as LSL to run and the value the page says it gives.

One TOML file per page (SLdocs keeps them in lsl/tests/<page>.toml):

    page = "llList2Integer"           # the page the claims come from
    vms = ["lsl2", "mono", "luau"]    # optional: the VMs to run on (default all three)
    globals = '''...'''               # optional: LSL globals and functions for this file's scripts
    allow = []                        # optional: functions the lint (generate.py) should let through

    [[claim]]
    id = "out-of-range"
    text = "If index describes a location not in src then zero is returned."   # quoted from the page
    # untestable = "needs a second avatar"   # instead of cases, when it can't be checked here

    [[claim.case]]
    id = "past-end"                   # optional; default c1, c2... within the claim
    expr = 'llList2Integer([1, 2, 3], 5)'
    expect = { integer = 0 }

A case is one of:
- `expr`: an expression; `expect` its value (values.from_expect), or `type` alone to record it unchecked. `setup`:
  statements before it, in a block of its own. `tol`: an absolute tolerance for floats. `expect = {error = "..."}` (with `type`):
  the expression should stop the script with a runtime error whose text contains that ("" for any).
- `script`: a whole script that reports with t_result("<name>", t_i(...)) (the header's encoders), asks the runner to
  act with t_wait("touch"), and ends with t_end(). `results`: {name = expected value, ...}.
- `compile`: a snippet; `compiles` = true or false; `error`: text the compiler's message should contain. `wrap`
  says what the snippet is: "statements" (the default without a default state), "event" (one event handler), or
  "script" (a whole script; the default when it has a default state). Compile scripts are saved stopped and never
  run. Cases expected to compile are checked many to a script (statements each in a function of their own, event
  handlers together in one state), and a script that doesn't compile is split until the culprit is alone.
Any case may set `vms` (a subset of the file's) and `timeout` (seconds). A claim may set `page` when a file
gathers claims from several pages (a sweep).
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .values import TYPES, BadValue, Value, from_expect

VMS = ("lsl2", "mono", "luau")
ACTIONS = ("touch", "sit", "stand")
ID = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")


class CaseError(ValueError):
    pass


@dataclass
class Case:
    page: str
    claim: str
    id: str
    kind: str                      # expr, script, compile
    code: str                      # the expression, script or snippet
    vms: tuple[str, ...]
    type: str | None = None        # expr: the value's type
    expect: Value | None = None    # expr: the documented value (None: recorded only)
    expect_error: str | None = None  # expr: a runtime error is the documented outcome
    setup: str = ""
    tol: float = 0.0
    results: dict[str, Value] = field(default_factory=dict)   # script
    compiles: bool = True          # compile
    error: str = ""                # compile: text of the compiler's message
    wrap: str = "statements"       # compile: statements, event, script
    timeout: float = 0.0

    @property
    def ref(self) -> str:
        return f"{self.page}/{self.claim}/{self.id}"


@dataclass
class Claim:
    id: str
    text: str
    page: str = ""
    untestable: str = ""
    cases: list[Case] = field(default_factory=list)


@dataclass
class CaseFile:
    path: Path
    page: str
    vms: tuple[str, ...]
    globals: str = ""
    allow: tuple[str, ...] = ()
    claims: list[Claim] = field(default_factory=list)

    def cases(self) -> list[Case]:
        return [c for cl in self.claims for c in cl.cases]


def load(path: Path) -> CaseFile:
    try:
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise CaseError(f"{path}: not valid TOML: {e}") from None
    return parse(data, Path(path))


def parse(data: dict, path: Path = Path("<cases>")) -> CaseFile:
    where = str(path)

    def fail(msg: str):
        raise CaseError(f"{where}: {msg}")

    _only(data, {"page", "vms", "globals", "allow", "claim"}, fail, "the file")
    page = data.get("page")
    if not isinstance(page, str) or not page.strip():
        fail("`page` names the SLdocs page these claims come from")
    vms = _vms(data.get("vms", list(VMS)), fail, "the file")
    allow = data.get("allow", [])
    if not isinstance(allow, list) or not all(isinstance(a, str) for a in allow):
        fail("`allow` is a list of function names")
    cf = CaseFile(path, page, vms, _text(data.get("globals", ""), fail, "globals"), tuple(allow))
    claims = data.get("claim", [])
    if not isinstance(claims, list) or not claims:
        fail("no [[claim]] tables")
    seen = set()
    for i, cl in enumerate(claims, 1):
        if not isinstance(cl, dict):
            fail(f"claim {i} isn't a table")
        cid = cl.get("id", f"claim{i}")
        if not isinstance(cid, str) or not ID.match(cid) or cid in seen:
            fail(f"claim {i}: `id` must be unique, 1-40 letters, digits, '_', '-' or '.': {cid!r}")
        seen.add(cid)
        cw = f"claim {cid!r}"
        _only(cl, {"id", "text", "untestable", "case", "page"}, fail, cw)
        text = cl.get("text")
        if not isinstance(text, str) or not text.strip():
            fail(f"{cw}: `text` quotes the sentence from the page")
        claim = Claim(cid, text.strip(), page=_text(cl.get("page", page), fail, f"{cw} page").strip() or page,
                      untestable=_text(cl.get("untestable", ""), fail, f"{cw} untestable").strip())
        cases = cl.get("case", [])
        if claim.untestable and cases:
            fail(f"{cw}: untestable, yet it has cases")
        if not claim.untestable and not cases:
            fail(f"{cw}: no [[claim.case]] tables (or say why it's `untestable`)")
        ids = set()
        for j, c in enumerate(cases, 1):
            case = _case(c, cf, cid, j, fail)
            case.page = claim.page
            if case.id in ids:
                fail(f"{cw}: two cases named {case.id!r}")
            ids.add(case.id)
            claim.cases.append(case)
        cf.claims.append(claim)
    return cf


def _case(c, cf: CaseFile, claim: str, j: int, fail) -> Case:
    if not isinstance(c, dict):
        fail(f"claim {claim!r} case {j} isn't a table")
    cid = c.get("id", f"c{j}")
    w = f"case {claim}/{cid}"
    if not isinstance(cid, str) or not ID.match(cid):
        fail(f"{w}: `id` is 1-40 letters, digits, '_', '-' or '.'")
    kinds = [k for k in ("expr", "script", "compile") if k in c]
    if len(kinds) != 1:
        fail(f"{w}: give one of `expr`, `script` or `compile`")
    kind = kinds[0]
    allowed = {"id", kind, "vms", "timeout"} | {
        "expr": {"expect", "type", "setup", "tol"}, "script": {"results"}, "compile": {"compiles", "error", "wrap"}}[kind]
    _only(c, allowed, fail, w)
    code = _text(c[kind], fail, f"{w} {kind}")
    if not code.strip():
        fail(f"{w}: `{kind}` is empty")
    vms = _vms(c.get("vms", list(cf.vms)), fail, w)
    if set(vms) - set(cf.vms):
        fail(f"{w}: `vms` outside the file's ({', '.join(cf.vms)})")
    timeout = c.get("timeout", 0)
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout < 0:
        fail(f"{w}: `timeout` is seconds")
    case = Case(cf.page, claim, cid, kind, code.strip(), vms, timeout=float(timeout))
    try:
        if kind == "expr":
            exp = c.get("expect")
            if isinstance(exp, dict) and set(exp) == {"error"}:
                case.expect_error = _text(exp["error"], fail, f"{w} expect.error")
            elif exp is not None:
                case.expect = from_expect(exp)
            t = c.get("type", case.expect.type if case.expect else None)
            if t is None:
                fail(f"{w}: give `expect`, or `type` to record the value unchecked (or with an expected error)")
            if t not in TYPES:
                fail(f"{w}: unknown type {t!r}")
            if case.expect and case.expect.type != t:
                fail(f"{w}: `type` {t} but `expect` is a {case.expect.type}")
            case.type = t
            case.setup = _text(c.get("setup", ""), fail, f"{w} setup").strip()
            tol = c.get("tol", 0.0)
            if not isinstance(tol, (int, float)) or isinstance(tol, bool) or tol < 0:
                fail(f"{w}: `tol` is a number, 0 or more")
            case.tol = float(tol)
        elif kind == "script":
            res = c.get("results", {})
            if not isinstance(res, dict) or not res:
                fail(f"{w}: `results` maps each t_result name to its expected value")
            for name, spec in res.items():
                if not ID.match(name):
                    fail(f"{w}: result name {name!r}")
                case.results[name] = from_expect(spec)
            if "t_end()" not in code:
                fail(f"{w}: a script case ends with t_end()")
        else:
            comp = c.get("compiles", True)
            if not isinstance(comp, bool):
                fail(f"{w}: `compiles` is true or false")
            case.compiles = comp
            case.error = _text(c.get("error", ""), fail, f"{w} error")
            if case.error and comp:
                fail(f"{w}: an `error` to expect, yet `compiles` is true")
            from .generate import has_state
            wrap = c.get("wrap", "script" if has_state(code) else "statements")
            if wrap not in ("statements", "event", "script"):
                fail(f"{w}: `wrap` is statements, event or script")
            case.wrap = wrap
    except BadValue as e:
        fail(f"{w}: {e}")
    return case


def _only(d: dict, keys: set, fail, what: str):
    extra = set(d) - keys
    if extra:
        fail(f"{what}: unknown key(s) {', '.join(sorted(extra))} (known: {', '.join(sorted(keys))})")


def _text(v, fail, what: str) -> str:
    if not isinstance(v, str):
        fail(f"{what} is text")
    return v


def _vms(v, fail, what: str) -> tuple[str, ...]:
    if not isinstance(v, list) or not v or any(x not in VMS for x in v):
        fail(f"{what}: `vms` is a list from {', '.join(VMS)}")
    return tuple(dict.fromkeys(v))
