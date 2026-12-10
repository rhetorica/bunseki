# Roadmap

Bunseki exists to let a coding agent test things in Second Life rather than guess at them. Its first job is to
check the LSL documentation in [rhetorica/SLdocs](https://github.com/rhetorica/SLdocs) against what the grid
really does; its second, to check the RLV and RLVa analyses there.

The account is `BunsekiBot`, flagged as a scripted agent. Testing starts on Agni, at public sandboxes, within
Linden Lab's Scripted Agent Policy: no security work, no dealings with strangers beyond what a sandbox visit
needs.

## Phase 0: running

- [x] An account, flagged as a scripted agent.
- [ ] A host: the container on a Linux server, driven by Claude Code there or through `claude remote-control`.
- [ ] First login through noVNC, by the person; `bunseki up` from the saved login after that.
- [ ] `bunseki selfcheck` at a sandbox: the scripted-agent flag, confirmed in world.
- [ ] A smoke test: rez a prim, save a script into it, read its chat back, take it, leave.

## Phase 1: a client for testing (this fork)

- [x] Strip what belongs to an agent's life rather than to testing: the keeper, the memory folder, hearing, the
  tools sandbox, recall.
- [x] Switches for the social features (place search, profile, friendship, calls, MCPL), off by default.
- [x] Lower spending caps.
- [x] Rename the Python side, so Bunseki and Ibasho install side by side.
- [ ] Try the container end to end on the host.
- [ ] Decide whether to keep `bunseki watch`'s social filtering (crowds, digests, greetings) or make a plainer
  event stream the default for tests.

## Phase 2: an LSL test harness

Each test runs as a small generated script on a prim of the avatar's own, saved through the script editor link and
reporting by `llOwnerSay` in a typed, exact encoding: the compiler is part of the test, and every case runs on all
three VMs (LSO, Mono, LSL on Luau). A resident probe comes after, once that has been through a few rounds of tests.

- [x] Case files: one TOML file per SLdocs page (`lsl/tests/` there), each claim quoted from the page with its
  cases: an expression and its documented value, a whole script for events, or a compile check.
- [x] A generator and a lint: case files to scripts (`src/bunseki/lsltest/`, `lsl/lsltest_header.lsl`), refusing
  functions that reach other people or the outside.
- [x] A runner: `bunseki lsltest run`, on a bench prim, results as JSON lines with the region, its simulator version
  and the date. A batch that won't compile is split to find the case; one that stops on a runtime error starts again
  after it.
- [ ] A first run in world, and the encoding checked on each VM.
- [ ] Sweeps generated from SLdocs' metadata and `sources/keywords_lsl_default.xml`: every constant's value, every
  function's signature compiling, forced delays.
- [ ] Cases drawn from the SLdocs pages (`lsl/html/`), starting with functions whose pages are thin, disputed or
  newer than the 2025 wiki snapshot.
- [ ] Events and side effects (`touch`, `collision`, `changed`, rezzing, permissions) as script cases, with the
  runner touching, sitting or rezzing when the script asks; effects only a viewer sees, through the viewer.
- [ ] A report per page: confirmed, contradicted, or untestable here, fed back into SLdocs.
- [ ] A resident probe in the shape of automaton's interlocutor, for many arguments to pure functions: requests on
  a negative channel, answers by `llOwnerSay`, generated per run with only the functions it calls.

## Phase 3: RLV and RLVa

- [ ] Port the viewer's LEAP patches onto Firestorm (RLVa), and onto Marine Kelley's RLV and CoolVL.
- [ ] A Bunseki viewer build of its own for each, which renames the viewer-side names (`Ibasho*` pumps and
  settings, folders) at last.
- [ ] Test the commands `cross-rlv/comparison.tsv` marks as differing, and the `class="unverified"` claims in the
  RLV and RLVa pages.

## Alongside

- [ ] An avatar of its own: the Claude Code mascot, built from cube prims, as a test of the build tools.
