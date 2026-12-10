"""`bunseki lsltest`: run LSL case files (SLdocs lsl/tests/*.toml) on a bench prim and record what the grid does."""

from __future__ import annotations

import json
from pathlib import Path

from ..api import ApiError
from ..lsltest import cases as cases_mod
from ..lsltest import generate, runner
from .common import Ctx, Fail, need_bunseki, position, short

BENCH_NAME = "bunseki lsltest"


def register(sub):
    p = sub.add_parser("lsltest", help="test LSL documentation claims in world: case files to scripts to results")
    s = p.add_subparsers(dest="lsltest_command", required=True, metavar="ACTION")
    q = s.add_parser("check", help="read and lint case files, without the grid")
    q.add_argument("files", nargs="+")
    q.set_defaults(fn=check)
    q = s.add_parser("gen", help="print the scripts a run would save, without the grid")
    q.add_argument("file")
    q.add_argument("--vm", default="mono", choices=cases_mod.VMS)
    q.set_defaults(fn=gen)
    q = s.add_parser("run", help="run case files on a bench prim (made above you, deleted after, unless --bench)")
    q.add_argument("files", nargs="+")
    q.add_argument("--vm", action="append", choices=cases_mod.VMS, help="only these VMs (repeatable)")
    q.add_argument("--bench", help="one of your objects to run in, instead of a new prim")
    q.add_argument("--keep", action="store_true", help="leave the new bench prim in place")
    q.add_argument("--out", help="also write the results here, one JSON object a line")
    q.add_argument("--batch", type=int, help="expression cases per script (default 15 on lsl2, 40 otherwise)")
    q.add_argument("--pace", type=float, default=0.0, help="seconds a script waits after each line it says")
    q.set_defaults(fn=run)


def _load(ctx: Ctx, files) -> list[cases_mod.CaseFile]:
    out = []
    for f in files:
        try:
            cf = cases_mod.load(ctx.agent_path(f, "case file"))
            generate.check(cf)
        except (cases_mod.CaseError, generate.LintError) as e:
            raise Fail(str(e)) from None
        out.append(cf)
    return out


def check(ctx: Ctx, a):
    for cf in _load(ctx, a.files):
        kinds: dict[str, int] = {}
        for c in cf.cases():
            kinds[c.kind] = kinds.get(c.kind, 0) + 1
        untestable = sum(1 for cl in cf.claims if cl.untestable)
        print(f"{cf.path.name}: {cf.page}, {len(cf.claims)} claim(s), "
              + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
              + (f", {untestable} untestable" if untestable else "") + f"; VMs {', '.join(cf.vms)}")


def gen(ctx: Ctx, a):
    cf, = _load(ctx, [a.file])
    mine = [c for c in cf.cases() if a.vm in c.vms]
    exprs = [c for c in mine if c.kind == "expr"]
    size = runner.DEFAULT_BATCH[a.vm]
    scripts = [generate.expr_script(f"gen.{i + 1}", a.vm, exprs[j:j + size], cf.globals)
               for i, j in enumerate(range(0, len(exprs), size))]
    scripts += [generate.script_script("gen.s", a.vm, c, cf.globals) for c in mine if c.kind == "script"]
    scripts += [generate.compile_script("gen.c", a.vm, c) for c in mine if c.kind == "compile"]
    for s in scripts:
        print(f"// ===== {s.kind}: {', '.join(c.ref for c in s.cases)} ({s.vm})")
        print(s.source)


def run(ctx: Ctx, a):
    files = _load(ctx, a.files)
    out = ctx.agent_path(a.out, "results file") if a.out else None
    need_bunseki(ctx, "lsltest run")
    api = ctx.api
    made = None
    if a.bench:
        from .common import rid
        from .make import mine_or_fail
        bench = rid(ctx, a.bench)
        mine_or_fail(ctx, bench)
    else:
        here = position(ctx)["region"]
        try:
            r = api.op("IbashoBuild", "create", {"shape": "box", "scale": [0.3, 0.3, 0.3], "phantom": True,
                                                 "name": BENCH_NAME, "pos": [here[0], here[1], here[2] + 1.5]},
                       timeout=20)
        except ApiError as e:
            raise Fail(f"can't make a bench prim here ({e}): run it in a sandbox, or give --bench") from None
        from .make import unselect_on_sim
        made = bench = r["id"]
        unselect_on_sim(ctx, bench)
        print(f"bench {short(bench)}")
    batch = {vm: a.batch for vm in cases_mod.VMS} if a.batch else None
    r = runner.Runner(runner.LiveBench(ctx, bench), batch=batch, pace=a.pace, log=print)
    results = []
    try:
        for cf in files:
            got = r.file(cf, a.vm)
            results += got
            if out:
                with open(out, "a", encoding="utf-8") as fh:
                    for res in got:
                        fh.write(json.dumps(res.to_json(), ensure_ascii=False) + "\n")
            for res in got:
                where = f"{res.page}/{res.claim}" + (f"/{res.case}" if res.case else "") + (f" [{res.vm}]" if res.vm else "")
                print(f"{res.verdict.upper():13} {where}" + (f": {res.detail}" if res.detail else ""))
    finally:
        if made and not a.keep:
            try:
                api.op("IbashoBuild", "delete", {"ids": [made]})
            except ApiError as e:
                print(f"(couldn't delete the bench {short(made)}: {e})")
    counts = runner.summary(results)
    print(f"run {r.run}: " + ", ".join(f"{n} {v}" for v, n in sorted(counts.items()))
          + (f"; results in {Path(out)}" if out else ""))
