"""bunseki lsltest without the grid: values, case files, generated scripts, and judging against a fake bench."""

from __future__ import annotations

import base64
import math
import random
import struct
import textwrap

import pytest

from bunseki.cli import main
from bunseki.lsltest import cases, generate, runner, values
from bunseki.lsltest.values import Value, decode, from_expect, same


# ---------- the header's float encoding, step for step ----------

def lsl_fx(f: float) -> str:
    """lsl/lsltest_header.lsl's t_fx, in Python, on 32-bit floats."""
    f = values.f32(f)
    if f != f:
        return "nan"
    sign = ""
    if f == 0.0:
        return ("-" if math.copysign(1, f) < 0 else "") + "0x0p0"
    if f < 0:
        sign, f = "-", -f
    if f * 0.5 == f:
        return sign + "inf"
    e = 0
    while f >= 16777216.0:
        f = values.f32(f * 0.5)
        e += 1
    while f < 8388608.0:
        f = values.f32(f * 2.0)
        e -= 1
    m = int(f)
    assert m == f
    return f"{sign}0x{m:x}p{e}"


def enc(v: Value) -> str:
    """A value as the header's t_i, t_f... say it."""
    t = v.type
    if t == "integer":
        return f"i:{v.value}"
    if t == "float":
        return "f:" + lsl_fx(v.value)
    if t in ("string", "key"):
        return t[0] + ":" + base64.b64encode(v.value.encode()).decode()
    if t in ("vector", "rotation"):
        return t[0] + ":" + ",".join(lsl_fx(c) for c in v.value)
    return "l:" + ";".join(enc(e) for e in v.value)


@pytest.mark.parametrize("x", [1.0, -1.0, 0.1, 1.5, 3.4028234663852886e38, 1.401298464324817e-45,
                               1.1754943508222875e-38, 16777215.0, 16777216.0, 123456.789, -2.5e-20])
def test_float_encoding_is_exact(x):
    x = values.f32(x)
    v = decode("f:" + lsl_fx(x))
    assert v.value == x and not v.inexact


def test_float_encoding_random_bits():
    rnd = random.Random(7)
    for _ in range(3000):
        x = struct.unpack("<f", struct.pack("<I", rnd.getrandbits(32)))[0]
        got = decode("f:" + lsl_fx(x)).value
        assert (math.isnan(x) and math.isnan(got)) or (got == x and math.copysign(1, got) == math.copysign(1, x))


def test_special_floats():
    assert math.isnan(decode("f:nan").value)
    assert decode("f:inf").value == math.inf and decode("f:-inf").value == -math.inf
    z = decode("f:-0x0p0").value
    assert z == 0 and math.copysign(1, z) < 0
    assert decode("f:0x3p-1~").inexact


def test_decode_types():
    assert decode("i:-7") == Value("integer", -7)
    assert decode("s:" + base64.b64encode("añ|;\n".encode()).decode()) == Value("string", "añ|;\n")
    assert decode("k:" + base64.b64encode(b"not a uuid").decode()).type == "key"
    assert decode("v:0x1p0,0x0p0,-0x3p-1").value == (1.0, 0.0, -1.5)
    lst = decode("l:i:1;s:YQ==;f:0x1p-1;r:0x0p0,0x0p0,0x0p0,0x1p0")
    assert [e.type for e in lst.value] == ["integer", "string", "float", "rotation"]
    assert decode("l:") == Value("list", [])
    for bad in ("x:1", "i:1.5", "v:0x1p0,0x1p0", "s:!!", "f:abc", "nothing"):
        with pytest.raises(values.BadValue):
            decode(bad)


def test_expectations_and_comparison():
    assert from_expect({"float": 0.1}).value == values.f32(0.1)
    assert from_expect({"vector": [1, 2, 3]}).value == (1.0, 2.0, 3.0)
    assert from_expect({"list": [{"integer": 1}, {"string": "a"}]}).value[1] == Value("string", "a")
    for bad in ({"integer": 1.5}, {"integer": 2 ** 31}, {"vector": [1, 2]}, {"thing": 1}, {"integer": 1, "float": 1},
                {"list": [{"list": []}]}, {"float": "x"}):
        with pytest.raises(values.BadValue):
            from_expect(bad)
    assert same(from_expect({"float": "nan"}), decode("f:nan"))
    assert not same(from_expect({"float": 0.0}), decode("f:-0x0p0"))
    assert same(from_expect({"float": 1.0}), decode("f:0x800001p-23"), tol=1e-6)
    assert not same(from_expect({"float": 1.0}), decode("f:0x800001p-23"))
    assert not same(from_expect({"string": "1"}), decode("i:1"))
    assert not same(from_expect({"list": [{"integer": 1}]}), decode("l:i:1;i:2"))


# ---------- case files ----------

GOOD = """
page = "llList2Integer"
vms = ["mono", "lsl2"]

[[claim]]
id = "out-of-range"
text = "If index describes a location not in src then zero is returned."

[[claim.case]]
expr = 'llList2Integer([1, 2, 3], 5)'
expect = { integer = 0 }

[[claim.case]]
id = "neg"
expr = 'llList2Integer(L, -4)'
setup = 'list L = [1, 2, 3];'
expect = { integer = 0 }

[[claim]]
id = "two-avatars"
text = "Something needing a stranger."
untestable = "needs a second avatar"
"""


def test_case_file_parses(tmp_path):
    p = tmp_path / "x.toml"
    p.write_text(GOOD, encoding="utf-8")
    cf = cases.load(p)
    assert cf.page == "llList2Integer" and cf.vms == ("mono", "lsl2")
    c1, c2 = cf.cases()
    assert (c1.id, c1.type, c1.vms) == ("c1", "integer", ("mono", "lsl2"))
    assert c2.setup == "list L = [1, 2, 3];" and c2.ref == "llList2Integer/out-of-range/neg"
    assert cf.claims[1].untestable == "needs a second avatar"


@pytest.mark.parametrize("change, says", [
    (("expect = { integer = 0 }\n\n[[claim.case]]\nid", "expect = { integer = 0 }\nbogus = 1\n\n[[claim.case]]\nid"),
     "unknown key"),
    (('id = "neg"', 'id = "c1"'), "two cases"),
    (('untestable = "needs a second avatar"', 'untestable = "x"\n[[claim.case]]\nexpr = "1"\ntype = "integer"'),
     "untestable, yet"),
    (("expect = { integer = 0 }\n\n[[claim]]", 'expect = { integer = 0 }\ntype = "float"\n\n[[claim]]'), "`type` float"),
    (('vms = ["mono", "lsl2"]', 'vms = ["java"]'), "`vms`"),
    (('page = "llList2Integer"', ''), "`page`"),
])
def test_case_file_mistakes(change, says):
    text = GOOD.replace(*change)
    assert text != GOOD
    with pytest.raises(cases.CaseError, match=says):
        cases.parse(__import__("tomllib").loads(text))


# ---------- scripts ----------

def test_lint():
    assert generate.lint('llOwnerSay("llSay(0, x)"); // llEmail\n/* llGiveMoney */') == []
    assert generate.lint("llSay(0, x); llSay(1, y);") == ["llSay (public chat)"]
    assert generate.lint("llSay(-5, x);", allow=["llSay"]) == []
    cf = cases.parse(__import__("tomllib").loads(GOOD.replace("llList2Integer(L, -4)", "llInstantMessage(llGetOwner(), \"x\")")))
    with pytest.raises(generate.LintError, match="llInstantMessage"):
        generate.check(cf)


def test_expr_script():
    cf = cases.parse(__import__("tomllib").loads(GOOD))
    s = generate.expr_script("r1.1", "mono", cf.cases(), "integer G = 1;", pace=0.2)
    assert 'string T_PREFIX = "BUNSEKI|t|r1.1|";' in s.source
    assert "@RUN@" not in s.source and "@PACE@" not in s.source and "llSleep(0.2);" in s.source
    assert 't_result("0", t_i((llList2Integer([1, 2, 3], 5))));' in s.source
    assert "list L = [1, 2, 3];" in s.source and "integer G = 1;" in s.source
    assert s.source.index("t_ctx();") < s.source.index('t_result("1"') < s.source.index("t_end();")
    assert s.source.count("{") == s.source.count("}")
    with pytest.raises(ValueError):
        generate.header("bad|run")


def test_compile_script_wraps_statements():
    c = cases.Case("p", "c", "x", "compile", "integer i = llFoo();", ("mono",), compiles=False)
    assert "state_entry()" in generate.compile_script("r.1", "mono", c).source
    c.code, c.wrap = "default { touch_start(integer n) { } }", "script"
    assert generate.compile_script("r.1", "mono", c).source == c.code


def sweep_file():
    text = 'page = "sweep"\nvms = ["mono"]\n'
    for i, (code, wrap) in enumerate([("integer r = llAbs(0);", "statements"), ("llBAD(0);", "statements"),
                                      ("float f = llFrand(1.0);", "statements"),
                                      ("touch_start(integer n)\n{\n}", "event"), ("timer()\n{\n}", "event")]):
        text += f'[[claim]]\nid = "k{i}"\npage = "p{i}"\ntext = "t"\n[[claim.case]]\ncompile = \'\'\'{code}\'\'\'\nwrap = "{wrap}"\n'
    return cases.parse(__import__("tomllib").loads(text))


def test_compile_checks_are_batched_and_split():
    cf = sweep_file()
    assert [c.page for c in cf.cases()] == ["p0", "p1", "p2", "p3", "p4"]
    s = generate.compile_batch("r.1", "mono", cf.cases()[3:])
    assert "default\n{\n    state_entry()" in s.source and "touch_start(integer n)" in s.source
    s = generate.compile_batch("r.1", "mono", cf.cases()[:3])
    assert "c0()\n{\n    integer r = llAbs(0);\n}" in s.source and "c2()" in s.source

    class Compiler(FakeBench):
        def compile(self, script):
            self.scripts.append(script)
            ok = "llBAD" not in script.source
            return runner.Outcome(ok, [] if ok else ["line 5: ERROR: Name not defined"])
    bench = Compiler({})
    res = runner.Runner(bench).file(cf)
    assert [(r.page, r.verdict) for r in res] == [("p0", "pass"), ("p1", "fail"), ("p2", "pass"), ("p3", "pass"),
                                                  ("p4", "pass")]
    assert "Name not defined" in res[1].detail
    assert len(bench.scripts) < 8


def test_compile_cases_skip_the_lint():
    cf = cases.parse(__import__("tomllib").loads(
        'page = "llGiveMoney"\n[[claim]]\nid = "sig"\ntext = "t"\n[[claim.case]]\ncompile = "integer r = llGiveMoney(NULL_KEY, 0);"\n'))
    generate.check(cf)


# ---------- judging, with a fake bench ----------

class FakeBench:
    """Plays the scripts: each expression case answers with `answers[code]` (a Value), raises if it's an Exception,
    or won't compile if 'BAD' is in its code. Values longer than `split` characters come in parts."""

    def __init__(self, answers, split=900, script_lines=None, compiled=True):
        self.answers = answers
        self.split = split
        self.script_lines = script_lines or []
        self.compiled_ok = compiled
        self.scripts = []

    def _say(self, tag, body):
        parts = [body[i:i + self.split] for i in range(0, len(body), self.split)] or [""]
        return [f"{tag}|{k + 1}/{len(parts)}|{p}" for k, p in enumerate(parts)]

    def run(self, script, timeout):
        self.scripts.append(script)
        if any("BAD" in c.code for c in script.cases):
            return runner.Outcome(False, ["line 9 col 4: ERROR: Name not defined within scope"])
        ctx = ";".join(base64.b64encode(s.encode()).decode() for s in ("2026.12.01", "Second Life Server", "Sandbox",
                                                                       "2026-12-10T00:00:00Z")) + ";65536"
        lines = self._say("CTX", ctx)
        if script.kind == "script":
            return runner.Outcome(True, lines=lines + self.script_lines, ended=True, actions=["touch"])
        for i, c in enumerate(script.cases):
            a = self.answers[c.code]
            if isinstance(a, Exception):
                return runner.Outcome(True, lines=lines, errors=[str(a)])
            lines += self._say(f"R|{i}", enc(a))
        return runner.Outcome(True, lines=lines + self._say("END", ""), ended=True)

    def compile(self, script):
        self.scripts.append(script)
        return runner.Outcome(self.compiled_ok, [] if self.compiled_ok else ["line 3: ERROR: Syntax error"])


def expr_file(*specs):
    text = 'page = "p"\nvms = ["mono"]\n[[claim]]\nid = "c"\ntext = "t"\n'
    for code, expect in specs:
        text += f"[[claim.case]]\nexpr = '{code}'\n{expect}\n"
    return cases.parse(__import__("tomllib").loads(text))


def test_runner_judges_and_records_context():
    cf = expr_file(("1 + 1", "expect = { integer = 2 }"), ("0.1", "expect = { float = 0.1 }"),
                   ("llGetRegionName()", 'type = "string"'), ("2", "expect = { integer = 3 }"))
    bench = FakeBench({"1 + 1": Value("integer", 2), "0.1": Value("float", values.f32(0.1)),
                       "llGetRegionName()": Value("string", "Sandbox"), "2": Value("integer", 2)})
    res = runner.Runner(bench, run="t1").file(cf)
    assert [r.verdict for r in res] == ["pass", "pass", "recorded", "fail"]
    assert res[3].detail == "expected 3, got 2" and res[3].actual == {"integer": 2}
    assert res[0].context["region"] == "Sandbox" and res[0].context["memory_limit"] == 65536
    assert len(bench.scripts) == 1 and res[0].to_json()["run"] == "t1"


def test_runner_reassembles_long_values():
    long = "x" * 3000
    cf = expr_file(("llList2String([], 0)", f'expect = {{ string = "{long}" }}'))
    bench = FakeBench({"llList2String([], 0)": Value("string", long)}, split=100)
    assert [r.verdict for r in runner.Runner(bench).file(cf)] == ["pass"]


def test_runner_finds_the_case_that_wont_compile():
    specs = [(f"{i}", f"expect = {{ integer = {i} }}") for i in range(7)]
    specs[4] = ("BAD", "expect = { integer = 4 }")
    cf = expr_file(*specs)
    bench = FakeBench({s[0]: Value("integer", int(s[0])) for s in specs if s[0] != "BAD"})
    res = runner.Runner(bench).file(cf)
    assert [r.verdict for r in res] == ["pass"] * 4 + ["compile-error"] + ["pass"] * 2
    assert "Name not defined" in res[4].detail


def test_runner_starts_again_after_a_runtime_error():
    cf = expr_file(("1", "expect = { integer = 1 }"), ("1 / 0", 'expect = { error = "Math Error" }\ntype = "integer"'),
                   ("1.0 / 0", "expect = { float = 0 }"), ("3", "expect = { integer = 3 }"))
    bench = FakeBench({"1": Value("integer", 1), "1 / 0": RuntimeError("Script run-time error: Math Error"),
                       "1.0 / 0": RuntimeError("Math Error"), "3": Value("integer", 3)})
    res = runner.Runner(bench).file(cf)
    assert [r.verdict for r in res] == ["pass", "pass", "error", "pass"]
    assert len(bench.scripts) == 3


def test_runner_timeout_without_errors():
    cf = expr_file(("llSleep(100)", 'type = "integer"'))

    class Silent(FakeBench):
        def run(self, script, timeout):
            return runner.Outcome(True, lines=[])
    assert [r.verdict for r in runner.Runner(Silent({})).file(cf)] == ["timeout"]


def test_script_and_compile_cases():
    text = textwrap.dedent('''
        page = "touch_start"
        vms = ["mono"]
        [[claim]]
        id = "fires"
        text = "Triggered when the agent starts touching."
        [[claim.case]]
        script = """
        default { state_entry() { t_wait("touch"); } touch_start(integer n) { t_result("n", t_i(n)); t_end(); } }
        """
        results = { n = { integer = 1 } }
        [[claim.case]]
        id = "bad"
        compile = "integer x = ;"
        compiles = false
        error = "syntax"
    ''')
    cf = cases.parse(__import__("tomllib").loads(text))
    bench = FakeBench({}, script_lines=["R|n|1/1|i:1"], compiled=False)
    res = runner.Runner(bench).file(cf)
    assert [(r.kind, r.verdict) for r in res] == [("script", "pass"), ("compile", "pass")]
    assert "did touch" in res[0].detail
    assert [r.verdict for r in runner.Runner(FakeBench({}, script_lines=["R|n|1/1|i:2"])).file(cf)][0] == "fail"
    assert [r.verdict for r in runner.Runner(FakeBench({}, compiled=True)).file(cf)][1] == "fail"


def test_untestable_claims_are_reported():
    cf = cases.parse(__import__("tomllib").loads(GOOD))
    res = runner.Runner(FakeBench({"llList2Integer([1, 2, 3], 5)": Value("integer", 0),
                                   "llList2Integer(L, -4)": Value("integer", 0)})).file(cf, ["mono"])
    assert [(r.claim, r.verdict, r.vm) for r in res] == [("two-avatars", "untestable", None),
                                                          ("out-of-range", "pass", "mono"),
                                                          ("out-of-range", "pass", "mono")]


# ---------- the command, without the grid ----------

def test_cli_check_and_gen(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("BUNSEKI_SESSION", raising=False)
    p = tmp_path / "llList2Integer.toml"
    p.write_text(GOOD, encoding="utf-8")
    assert main(["lsltest", "check", str(p)]) == 0
    assert "2 expr, 1 untestable" in capsys.readouterr().out
    assert main(["lsltest", "gen", str(p), "--vm", "lsl2"]) == 0
    out = capsys.readouterr().out
    assert "llList2Integer/out-of-range/c1" in out and "t_end();" in out
    p.write_text(GOOD.replace("llList2Integer(L, -4)", "llHTTPRequest(\"https://example.com\", [], \"\")"),
                 encoding="utf-8")
    assert main(["lsltest", "check", str(p)]) == 1
    assert "llHTTPRequest" in capsys.readouterr().err


def test_a_vm_the_bench_cant_use_is_unavailable():
    cf = expr_file(*[(f"{i}", f"expect = {{ integer = {i} }}") for i in range(3)])
    cf.vms = ("mono", "luau")
    for c in cf.cases():
        c.vms = ("mono", "luau")

    class NoLuau(FakeBench):
        def run(self, script, timeout):
            if script.vm == "luau" and script.cases[0].code != "0":
                raise RuntimeError("can't find it in the listing")
            return super().run(script, timeout)
    res = runner.Runner(NoLuau({f"{i}": Value("integer", i) for i in range(3)}), batch={"luau": 1}).file(cf)
    assert [(r.vm, r.verdict) for r in res] == [("mono", "pass")] * 3 + [("luau", "pass")] + [("luau", "unavailable")] * 2
    assert "listing" in res[-1].detail
    r = runner.Runner(NoLuau({f"{i}": Value("integer", i) for i in range(3)}), batch={"luau": 1})
    r.file(cf)
    tried = len(r.bench.scripts) if hasattr(r.bench, "scripts") else 0
    again = r.file(cf)   # a second file skips the VM without trying it
    assert [v.verdict for v in again if v.vm == "luau"] == ["unavailable"] * 3 and len(r.bench.scripts) == tried + 1


def test_live_bench_takes_an_unanswered_save_as_a_compile_error(monkeypatch):
    from bunseki.api import ApiError
    from bunseki.cli import make

    def save(*a, **k):
        raise ApiError("the viewer's script editor didn't answer object.content.save within 60 s (the ...", 504)

    monkeypatch.setattr(make, "save_script", save)
    monkeypatch.setattr(make, "find_item", lambda *a: None)
    bench = runner.LiveBench(ctx=None, object_id="00000000-0000-0000-0000-000000000001")
    s = generate.Script(run="r1", kind="compile", vm="mono", cases=[], source="default{state_entry(){}}")
    o = bench.compile(s)
    assert o.compiled is False and o.diagnostics == [runner.SAVE_UNANSWERED]

    def other(*a, **k):
        raise ApiError("something else", 500)

    monkeypatch.setattr(make, "save_script", other)
    with pytest.raises(ApiError):
        bench.compile(s)
