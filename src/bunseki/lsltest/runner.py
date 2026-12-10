"""Running case files on a bench prim and judging the results.

The judging (batching, splitting a batch that won't compile, starting again after a runtime error, comparing) is
kept apart from the grid: it talks to a `Bench`, which LiveBench implements with Bunseki's API and the tests with a
fake. One result per case and VM, written as JSON lines (Result.to_json).
"""

from __future__ import annotations

import base64
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Protocol

from ..api import ApiError
from . import generate
from .cases import ACTIONS, Case, CaseFile
from .values import BadValue, decode, same

PREFIX = "BUNSEKI|t|"
DEFAULT_BATCH = {"lsl2": 15, "mono": 40, "luau": 40}   # LSO scripts have 16 KB in all
COMPILE_BATCH = 60   # compile checks per script (split when one fails)
DEFAULT_TIMEOUT = 20.0   # seconds a script has to report everything, at least
PER_CASE = 1.0


@dataclass
class Outcome:
    """What a bench saw of one script."""
    compiled: bool
    diagnostics: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)    # the script's messages, after PREFIX<run>|
    errors: list[str] = field(default_factory=list)   # runtime errors from that script
    ended: bool = False                               # it said END
    actions: list[str] = field(default_factory=list)  # what the runner did when asked (W| lines)


class VmStopped(Exception):
    """The bench failed on a VM partway; `partial` holds what was judged before."""

    def __init__(self, cause: Exception, partial: list):
        super().__init__(str(cause))
        self.partial = partial


class Bench(Protocol):
    def run(self, script: generate.Script, timeout: float) -> Outcome: ...
    def compile(self, script: generate.Script) -> Outcome: ...


@dataclass
class Result:
    run: str
    page: str
    claim: str
    case: str
    vm: str | None
    kind: str
    verdict: str          # pass, fail, error, compile-error, timeout, recorded, untestable, unavailable
    code: str = ""
    expect: object = None
    actual: object = None
    detail: str = ""
    context: dict | None = None
    time: float = 0.0

    def to_json(self) -> dict:
        d = {k: v for k, v in vars(self).items() if v not in (None, "")}
        d["verdict"] = self.verdict
        return d


# ---------- reading a script's lines ----------

def split_line(msg: str) -> tuple[str, int, int, str]:
    """`R|3|1/2|payload` -> ("R|3", 1, 2, "payload")."""
    parts = msg.split("|")
    i = 2 if parts and parts[0] in ("R", "W") else 1
    if len(parts) < i + 2:
        raise BadValue(f"not a result line: {msg[:80]!r}")
    tag = "|".join(parts[:i])
    k, _, n = parts[i].partition("/")
    try:
        return tag, int(k), int(n), "|".join(parts[i + 1:])
    except ValueError:
        raise BadValue(f"not a result line: {msg[:80]!r}") from None


def gather(lines: list[str]) -> tuple[dict[str, str], dict | None]:
    """The complete values by tag (parts joined, in order) and the context line, decoded."""
    parts: dict[str, dict[int, str]] = {}
    total: dict[str, int] = {}
    for msg in lines:
        try:
            tag, k, n, body = split_line(msg)
        except BadValue:
            continue
        parts.setdefault(tag, {})[k] = body
        total[tag] = n
    whole = {t: "".join(p[i] for i in range(1, total[t] + 1)) for t, p in parts.items()
             if all(i in p for i in range(1, total[t] + 1))}
    return whole, context(whole.get("CTX"))


def context(body: str | None) -> dict | None:
    if body is None:
        return None
    f = body.split(";")
    if len(f) != 5:
        return {"raw": body}

    def text(s):
        try:
            return base64.b64decode(s).decode("utf-8")
        except ValueError:
            return s
    out = {"sim_version": text(f[0]), "sim_channel": text(f[1]), "region": text(f[2]),
           "timestamp": text(f[3])}
    try:
        out["memory_limit"] = int(f[4])
    except ValueError:
        out["memory_limit"] = f[4]
    return out


# ---------- running ----------

class Runner:
    def __init__(self, bench: Bench, run: str | None = None, batch: dict | None = None, pace: float = 0.0,
                 log: Callable[[str], None] = lambda s: None):
        self.bench = bench
        self.run = run or time.strftime("%Y%m%d") + "-" + secrets.token_hex(3)
        self.batch = {**DEFAULT_BATCH, **(batch or {})}
        self.pace = pace
        self.log = log
        self.n = 0
        self.unavailable: dict[str, str] = {}   # VM -> why: once a VM fails to save, later files skip it

    def _name(self) -> str:
        self.n += 1
        return f"{self.run}.{self.n}"

    def file(self, cf: CaseFile, vms=None) -> list[Result]:
        generate.check(cf)
        vms = [v for v in cf.vms if not vms or v in vms]
        out: list[Result] = []
        for claim in cf.claims:
            if claim.untestable:
                out.append(Result(self.run, cf.page, claim.id, "", None, "", "untestable", detail=claim.untestable))
        for vm in vms:
            mine = [c for c in cf.cases() if vm in c.vms]
            if vm in self.unavailable:
                out += [self._result(c, vm, "unavailable", detail=f"couldn't run on {vm}: {self.unavailable[vm]}")
                        for c in mine]
                continue
            got: list[Result] = []
            try:
                got += self.exprs(cf, vm, [c for c in mine if c.kind == "expr"])
                for c in mine:
                    if c.kind == "script":
                        got.append(self.script(cf, vm, c))
                got += self.compiles(vm, [c for c in mine if c.kind == "compile"])
            except Exception as e:   # the bench couldn't save on this VM (one the region doesn't run, say)
                if isinstance(e, VmStopped):
                    got += e.partial
                self.unavailable[vm] = str(e)
                self.log(f"{vm}: stopped: {e}")
                judged = {(r.claim, r.case) for r in got}
                got += [self._result(c, vm, "unavailable", detail=f"couldn't run on {vm}: {e}")
                        for c in mine if (c.claim, c.id) not in judged]
            out += got
        return out

    def _result(self, c: Case, vm: str, verdict: str, **kw) -> Result:
        return Result(self.run, c.page, c.claim, c.id, vm, c.kind, verdict, code=c.code, time=time.time(), **kw)

    def exprs(self, cf: CaseFile, vm: str, cases: list[Case]) -> list[Result]:
        done: dict[int, Result] = {}
        order = {id(c): i for i, c in enumerate(cases)}
        size = self.batch[vm]
        queue = deque(cases[i:i + size] for i in range(0, len(cases), size))
        while queue:
            batch = queue.popleft()
            script = generate.expr_script(self._name(), vm, batch, cf.globals, self.pace)
            timeout = max(DEFAULT_TIMEOUT, sum(c.timeout or PER_CASE for c in batch))
            self.log(f"{vm}: {len(batch)} case(s) in script {script.run}")
            try:
                o = self.bench.run(script, timeout)
            except Exception as e:
                raise VmStopped(e, [done[i] for i in sorted(done)]) from e
            if not o.compiled:
                if len(batch) > 1:   # find the case that won't compile: halves, until one is alone
                    half = len(batch) // 2
                    queue.extendleft([batch[half:], batch[:half]])
                else:
                    c = batch[0]
                    done[order[id(c)]] = self._result(c, vm, "compile-error", detail="; ".join(o.diagnostics))
                continue
            values, ctx = gather(o.lines)
            for i, c in enumerate(batch):
                enc = values.get(f"R|{i}")
                if enc is None:
                    if o.ended:
                        done[order[id(c)]] = self._result(c, vm, "error", detail="no value reported", context=ctx)
                        continue
                    # the script stopped here: this case's error (or a timeout), and the rest start again
                    err = "; ".join(o.errors)
                    if c.expect_error is not None and err and c.expect_error.lower() in err.lower():
                        verdict = "pass"
                    else:
                        verdict = "error" if err else "timeout"
                    done[order[id(c)]] = self._result(c, vm, verdict, expect={"error": c.expect_error}
                                                      if c.expect_error is not None else None,
                                                      detail=err, context=ctx)
                    if batch[i + 1:]:
                        queue.appendleft(batch[i + 1:])
                    break
                done[order[id(c)]] = self._judge(c, vm, enc, ctx)
        return [done[i] for i in sorted(done)]

    def _judge(self, c: Case, vm: str, enc: str, ctx) -> Result:
        try:
            got = decode(enc)
        except BadValue as e:
            return self._result(c, vm, "error", detail=str(e), actual={"raw": enc}, context=ctx)
        detail = "inexact float" if got.inexact else ""
        if c.expect_error is not None:
            return self._result(c, vm, "fail", expect={"error": c.expect_error}, actual=got.to_json(),
                                detail="no error: " + got.show(), context=ctx)
        if c.expect is None:
            ok = got.type == c.type
            return self._result(c, vm, "recorded" if ok else "fail", actual=got.to_json(), context=ctx,
                                detail=detail or ("" if ok else f"a {got.type}, not a {c.type}"))
        ok = same(c.expect, got, c.tol)
        if not ok:
            detail = (detail + "; " if detail else "") + f"expected {c.expect.show()}, got {got.show()}"
        return self._result(c, vm, "pass" if ok else "fail", expect=c.expect.to_json(), actual=got.to_json(),
                            detail=detail, context=ctx)

    def script(self, cf: CaseFile, vm: str, c: Case) -> Result:
        script = generate.script_script(self._name(), vm, c, cf.globals, self.pace)
        o = self.bench.run(script, max(DEFAULT_TIMEOUT, c.timeout))
        exp = {k: v.to_json() for k, v in c.results.items()}
        if not o.compiled:
            return self._result(c, vm, "compile-error", expect=exp, detail="; ".join(o.diagnostics))
        values, ctx = gather(o.lines)
        actual, problems = {}, []
        for name, want in c.results.items():
            enc = values.get(f"R|{name}")
            if enc is None:
                problems.append(f"{name}: not reported")
                continue
            try:
                got = decode(enc)
            except BadValue as e:
                problems.append(f"{name}: {e}")
                continue
            actual[name] = got.to_json()
            if not same(want, got):
                problems.append(f"{name}: expected {want.show()}, got {got.show()}")
        extra = sorted(t[2:] for t in values if t.startswith("R|") and t[2:] not in c.results)
        if extra:
            for name in extra:
                try:
                    actual[name] = decode(values[f"R|{name}"]).to_json()
                except BadValue:
                    actual[name] = {"raw": values[f"R|{name}"]}
        detail = "; ".join(problems + ([f"also reported {', '.join(extra)}"] if extra else []) + o.errors)
        if o.actions:
            detail = (detail + "; " if detail else "") + "did " + ", ".join(o.actions)
        if problems and not o.ended:
            verdict = "error" if o.errors else "timeout"
        else:
            verdict = "fail" if problems else "pass"
        return self._result(c, vm, verdict, expect=exp, actual=actual, detail=detail, context=ctx)

    def compiles(self, vm: str, cases: list[Case]) -> list[Result]:
        """Cases expected to compile go many to a script; one that doesn't compile is split down to the culprit."""
        out: dict[int, Result] = {}
        order = {id(c): i for i, c in enumerate(cases)}
        alone = [c for c in cases if not c.compiles or c.wrap == "script"]
        queue = deque()
        for wrap in ("statements", "event"):
            group = [c for c in cases if c.compiles and c.wrap == wrap]
            queue += [group[i:i + COMPILE_BATCH] for i in range(0, len(group), COMPILE_BATCH)]
        while queue:
            batch = queue.popleft()
            if len(batch) == 1:
                alone.append(batch[0])
                continue
            script = generate.compile_batch(self._name(), vm, batch)
            self.log(f"{vm}: {len(batch)} compile check(s) in script {script.run}")
            o = self.bench.compile(script)
            if o.compiled:
                for c in batch:
                    out[order[id(c)]] = self._result(c, vm, "pass", expect={"compiles": True},
                                                     actual={"compiles": True})
            else:
                half = len(batch) // 2
                queue.extendleft([batch[half:], batch[:half]])
        for c in alone:
            out[order[id(c)]] = self.compile(vm, c)
        return [out[i] for i in sorted(out)]

    def compile(self, vm: str, c: Case) -> Result:
        o = self.bench.compile(generate.compile_script(self._name(), vm, c))
        text = "; ".join(o.diagnostics)
        ok = o.compiled == c.compiles and (not c.error or c.error.lower() in text.lower())
        return self._result(c, vm, "pass" if ok else "fail",
                            expect={"compiles": c.compiles, **({"error": c.error} if c.error else {})},
                            actual={"compiles": o.compiled, **({"diagnostics": o.diagnostics} if o.diagnostics else {})},
                            detail="" if ok else (text or ("compiled" if o.compiled else "didn't compile")))


def summary(results: list[Result]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in results:
        out[r.verdict] = out.get(r.verdict, 0) + 1
    return out


# ---------- on the grid ----------

SAVE_UNANSWERED = ("no answer from the viewer to the save; it can't send a reply to a failed compile whose messages "
                   "aren't valid UTF-8, so this is taken as a compile error")


def unanswered_save(e: Exception) -> bool:
    return "didn't answer object.content.save" in str(e)

class LiveBench:
    """A prim of the avatar's own, through Bunseki's API: scripts saved with the script editor link (make.save_script),
    their owner-say lines read from the event log, runtime errors from the script editor's events and the debug
    channel. Each script removes itself at the end; one that doesn't (stopped, timed out) is deleted."""

    def __init__(self, ctx, object_id: str):
        self.ctx = ctx
        self.id = object_id

    def _save(self, script: generate.Script, running: bool):
        from ..cli import make
        name = f"lsltest {script.run} {script.vm}"
        try:
            r = make.save_script(self.ctx, self.id, name, script.source, running=running, vm=script.vm,
                                 check_contents=False, quiet=True, lsl=True)   # on luau: LSL compiled for Luau
        except ApiError as e:
            if not unanswered_save(e):
                raise
            # The viewer couldn't send its reply: where a compile fails it can carry bytes that aren't UTF-8 (a
            # viewer bug), and the save then times out. Taking that as "didn't compile" lets a batch be split down
            # to the culprit instead of losing the VM.
            return name, False, [SAVE_UNANSWERED]
        diags = [f"line {d.get('row')} col {d.get('column')}: {str(d.get('message', '')).strip()}"
                 for d in (r.get("diagnostics") or [])]
        return name, r.get("compiled") is not False, diags

    def _delete(self, name: str):
        from ..cli import make
        try:
            hit = make.find_item(self.ctx, self.id, name)
            if hit:
                self.ctx.api.rpc("object.item.delete", {"prim_id": hit[0], "item_id": hit[1]})
        except Exception:   # a leftover script in our own bench is untidy, not a failure of the run
            pass

    def compile(self, script: generate.Script) -> Outcome:
        name, ok, diags = self._save(script, running=False)
        self._delete(name)
        return Outcome(ok, diags)

    def run(self, script: generate.Script, timeout: float) -> Outcome:
        api = self.ctx.api
        since = api.seq()
        api.post_event("lsltest", {"script": script.run, "vm": script.vm, "start": True})
        name, ok, diags = self._save(script, running=True)
        o = Outcome(ok, diags)
        if not ok:
            self._delete(name)
            return o
        prefix = f"{PREFIX}{script.run}|"
        end = time.time() + timeout
        while time.time() < end and not o.ended:
            for e in api.events(since, wait=2, kinds=["chat", "editor"]):
                since = max(since, e["seq"])
                d = e.get("data") or {}
                if e["kind"] == "editor":
                    p = d.get("params") or {}
                    if d.get("method") == "runtime.error" and str(p.get("object_id") or "").lower() == self.id.lower():
                        o.errors.append(str(p.get("message") or "").strip())
                    continue
                msg = d.get("message") or ""
                if isinstance(msg, str) and msg.startswith(prefix):
                    body = msg[len(prefix):]
                    o.lines.append(body)
                    if body.startswith("END|"):
                        o.ended = True
                    elif body.startswith("W|"):
                        o.actions.append(self._act(body.split("|")[1]))
                        end = max(end, time.time() + DEFAULT_TIMEOUT)
                elif str(d.get("from_id") or "").lower() == self.id.lower() and d.get("chat_type") == 6:
                    o.errors.append(str(msg).strip())   # the debug channel: script errors, as a viewer shows them
        if not o.ended:
            self._delete(name)
        api.post_event("lsltest", {"script": script.run, "vm": script.vm, "end": True, "ended": o.ended})
        return o

    def _act(self, action: str) -> str:
        api = self.ctx.api
        if action not in ACTIONS:
            return f"refused {action!r}"
        if action == "touch":
            api.post("LLAgent", "requestTouch", {"obj_uuid": self.id})
        elif action == "sit":
            api.cmd("LLAgent", "requestSit", {"obj_uuid": self.id}, timeout=15)
        elif action == "stand":
            api.post("LLAgent", "requestStand")
        return action
