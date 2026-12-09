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

- [ ] A probe object: one script in world that takes calls from Bunseki and answers them, in the shape of
  automaton's interlocutor (a request on a channel, an id, a JSON answer). Its dispatch table generated from
  `sources/keywords_lsl_default.xml` in SLdocs, the freshest list of functions, constants and their signatures.
- [ ] A runner: test cases as files (a function, arguments, the documented result), run through the probe, results
  recorded with the region, its simulator version and the date.
- [ ] Cases drawn from the SLdocs pages (`lsl/html/`), starting with functions whose pages are thin, disputed or
  newer than the 2025 wiki snapshot.
- [ ] Events and side effects the probe can't return as a value (`touch`, `collision`, `changed`, rezzing,
  permissions), tested by a second script and observed through the viewer.
- [ ] A report per page: confirmed, contradicted, or untestable here, fed back into SLdocs.

## Phase 3: RLV and RLVa

- [ ] Port the viewer's LEAP patches onto Firestorm (RLVa), and onto Marine Kelley's RLV and CoolVL.
- [ ] A Bunseki viewer build of its own for each, which renames the viewer-side names (`Ibasho*` pumps and
  settings, folders) at last.
- [ ] Test the commands `cross-rlv/comparison.tsv` marks as differing, and the `class="unverified"` claims in the
  RLV and RLVa pages.

## Alongside

- [ ] An avatar of its own: the Claude Code mascot, built from cube prims, as a test of the build tools.
