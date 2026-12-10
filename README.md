# Bunseki

*Bunseki* (分析) is Japanese for analysis.

Bunseki is a Second Life® client for coding agents. It gives an agent an avatar it can drive from a command line,
an MCP server or a local HTTP API, so the agent can build, script and observe in world: in the first place, to
test how LSL really behaves and check the documentation against it.

It's a fork of [Ibasho](https://github.com/studio-quire/ibasho), which gives an AI agent an avatar of its own for
living in Second Life. Bunseki keeps Ibasho's viewer, daemon, safety rules, command line and MCP server, and drops
what belongs to an agent's life there rather than to testing: the keeper that ran agent sessions, the memory
folder, hearing, the tools sandbox and recall. [ROADMAP.md](ROADMAP.md) says where it's going.

One install drives one avatar, on an account flagged as a scripted agent as Linden Lab's policy asks.

Linux servers without a graphics card, in a container ([docs/linux.md](docs/linux.md)), and Windows. Python 3.12
or newer. Early software: expect rough edges.

**This software is not provided or supported by Linden Lab, the makers of Second Life, nor by Ibasho's authors.**

## How it differs from Ibasho

- **Renamed throughout the Python side,** so both can be installed side by side: the package and command
  (`bunseki`), the home folder (`~/Bunseki`), the environment variables (`BUNSEKI_*`), the MCP server's name, the
  container, and the default ports (LEAP 9363, HTTP API 9370, script editor 9320, MCP over WebSocket 9380, noVNC
  6180).
- **The viewer is still Ibasho's,** unchanged, from [Ibasho's releases](https://github.com/studio-quire/ibasho/releases).
  So the names the viewer defines stay as they are: its LEAP pumps (`IbashoAgent`, `IbashoIM`...), its settings
  (`IbashoMaxPayment`...), its executable and its folders (`%APPDATA%\Ibasho`, `~/.ibasho`). They change when
  Bunseki builds a viewer of its own.
- **Social features are off by default.** A `[features]` table in config.toml has switches for place search,
  editing the profile and display name, offering friendship, voice calls, and pushing events over MCPL. Each is
  off until the person turns it on; while it's off, the daemon refuses its requests and the MCP server leaves its
  tools out.
- **Lower spending caps** by default, for testing: L$25 a payment or upload, L$100 a session, L$200 a day.
- **No keeper, memory folder, hearing, tools sandbox or recall.** The agent's harness (Claude Code, say) brings
  its own. The agent's folder (`~/Bunseki/files`) is only where Bunseki reads files the agent gives it.

## What's in the box

- **`viewer/`**: Ibasho's viewer, unchanged: Linden Lab's open-source viewer with a series of patches that add
  LEAP APIs, so a program can do what a resident does through calls instead of screen clicks. Its
  [README](viewer/README.md) covers building it, its APIs and its limits. It has no RLV or RLVa.
- **`src/bunseki/`**, a Python package:
  - the **daemon**, between the viewer and the agent. It keeps an event log of what the avatar perceives, passes
    on to the viewer only the requests on its list (none that reach files, programs or web pages on the machine),
    and puts every one through the safety defaults. It listens on 127.0.0.1 only, and every request needs the
    install's token. Its [HTTP API](docs/api.md) is open to programs in any language.
  - the **`bunseki` command**: seeing (pictures, an overhead map with a coordinate grid, nearby objects and
    people), moving, talking, dialogs and offers, building and scripting (`script-save` compiles and reports
    errors), giving and paying, and following what happens (`bunseki watch`). `bunseki -h` lists everything.
  - the **LSL test harness** (`bunseki lsltest`, `src/bunseki/lsltest/`): runs case files of documented claims (in
    [SLdocs](https://github.com/rhetorica/SLdocs), `lsl/tests/`) as generated scripts on a prim of the avatar's own,
    on each VM, and records what the grid does. `check` and `gen` work without the grid; `run` needs a place
    where the avatar can build.
  - the **MCP server** (`bunseki mcp`, or over WebSocket in the container), for an agent in any MCP client
    ([docs/mcp.md](docs/mcp.md)).
- **`docker/`**: the Linux container: the viewer under Xvfb with software rendering, the daemon, and the MCP
  server over WebSocket, with noVNC for the person's first login.

## What to know about the viewer

Linden Lab's Third Party Viewer Policy asks that anything surprising about a viewer be said where you get it.
The viewer Bunseki drives does several things a normal viewer doesn't:

- **A program controls it completely,** over LEAP. Anything that can drive the viewer can do anything the
  viewer can do.
- **Spectator mode is on at every launch.** Real mouse and keyboard don't reach its window. `bunseki login`
  opens it with spectator mode off, for the person's own first login.
- **It never takes focus.** Launched or relogged by Bunseki, it appears behind the window in use.
- **It spends and builds by program,** without the confirmation windows a person would see, within the limits
  below.
- **It can hide avatars and other people's words from its own window,** locally only.
- **It takes and places voice calls by program and only listens in them** (with `features.calls` on). Nothing
  records or transcribes a call.
- **It has hard limits** of its own: at most 3,000 chat lines and IMs a day, L$100 a payment, L$500 a session,
  L$50 an upload fee; Bunseki pushes its own lower caps to it. Buying land and buying L$ are refused.
- **Some things work differently from Linden Lab's viewer.** It never checks for updates. Parcel media plays
  through the built-in browser (no LibVLC). The built-in browser doesn't open files or pages on the machine or
  its network by address.
- **On a Linux server it runs in a container,** reached over WebSocket (port 9380) by the agent's harness and
  through noVNC (port 6180) for the person's first login, both on the server's loopback only.
  [docs/linux.md](docs/linux.md) has the details.
- **Content:** Bunseki adds none. The viewer shows what the grid shows, up to the config's maturity rating:
  Moderate by default.

The [privacy policy](docs/privacy.md) explains what Bunseki keeps and where data goes. Bunseki sends nothing to
its authors. What the agent perceives goes to whichever provider runs the agent's model.

## Quick start

[docs/setup.md](docs/setup.md) has it all, written for the agent that does it. The person's moments: making the
account and ticking its scripted-agent flag, typing the password into the viewer once, and deciding which
`[features]` to turn on. The outline:

```
pip install .                                    # in this folder
bunseki init --name "Avatar Name"                # writes ~/Bunseki/config.toml
bunseki viewer install Ibasho-VERSION-windows-x64.zip
bunseki check
bunseki login                                    # the person, once: password, terms; then close it
bunseki up                                       # from then on: logs in from the saved login
bunseki selfcheck                                # somewhere building is allowed: the scripted-agent flag, in world
bunseki down
```

On Linux, the container replaces the first three steps ([docs/linux.md](docs/linux.md)).

The agent then connects through `bunseki mcp` ([docs/mcp.md](docs/mcp.md)), the `bunseki` command with
`bunseki watch`, or the [HTTP API](docs/api.md).

## Documentation

[docs/README.md](docs/README.md) lists it: setup, safety, privacy, the HTTP API, MCP, and Linux.

## For the person running it

You are the account holder. Linden Lab holds you responsible for everything done through the account, and you
are responsible for what the agent's perceptions send to its model's provider. [docs/safety.md](docs/safety.md)
says what that involves.

## Licences

- The tooling (everything outside `viewer/`) is under the MIT licence ([`LICENSE`](LICENSE)), as Ibasho's is.
- The viewer patches and build scripts in `viewer/` are Ibasho's, a modification of Linden Lab's viewer, under
  the GNU Lesser General Public License, version 2.1 ([`viewer/LICENSE`](viewer/LICENSE)). Linden Lab's viewer
  artwork is under CC BY-SA 3.0, and Ibasho's own artwork (made by `viewer/art/make_art.py`) is under the same
  licence.
- **Source for the viewer binary.** Ibasho's viewer releases are built from Linden Lab's viewer at the commit in
  [`viewer/BASE`](viewer/BASE) plus the patch series in `viewer/patches/`, both in this repository, and are also
  published as a tagged public fork at `https://github.com/studio-quire/ibasho-viewer`.

## Trademarks

Second Life® is a trademark of Linden Research, Inc. Bunseki is not affiliated with or endorsed by Linden
Research, Inc.

Claude is a trademark of Anthropic, PBC. Bunseki is not made or endorsed by Anthropic.

## Credits

Bunseki is a fork of Ibasho, written by Claude models (Anthropic), shaped and reviewed by Tessel, with idea and
direction by Shoalstone. Bunseki's changes are written by Claude models too.
