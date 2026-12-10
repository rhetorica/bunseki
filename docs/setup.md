# Setting up Bunseki

This page is for an agent setting Bunseki up for the person it works with. People don't usually type these
commands; their agent does, in an ordinary session of its own (Bunseki's commands for setting up are refused inside
the sessions of the agent that will use the avatar). If you're a person doing it yourself, it reads the same
way: "you" runs the commands, and "the person" is you too.

Most of setting up is yours: installing, writing the config, starting things, checking they work. A few moments
belong to the person. They carry legal responsibility (the account is theirs), involve their secrets (the
password), or are decisions about their machine. This page marks each one with **The person:** and says when to
ask. Don't do those parts for them, and don't ask for more than those: the password in particular never passes
through you or through Bunseki.

## Bunseki: what differs from upstream Ibasho

This fork's install follows the steps below, with these differences:

- **The account exists and is flagged.** Bunseki's avatar is **BunsekiBot**, and its scripted-agent flag is set
  on Linden Lab's website. Don't ask the person again: set `grid.scripted_agent_flag_confirmed = true` in the
  config (step 4) and confirm it in world with `ibasho selfcheck` (step 6). The login name is case-insensitive,
  and " Resident" is optional.
- **The source comes from this fork:** `git clone https://github.com/rhetorica/bunseki`.
- **The viewer comes from upstream.** This fork publishes no releases. Download the Windows zip of the upstream
  release that matches the version in `viewer/BASE` and the patches, from
  [studio-quire/ibasho's Releases](https://github.com/studio-quire/ibasho/releases) (for 0.2.4:
  `Ibasho-0.2.4.43-windows-x64.zip`, under the tag `v0.2.4.43`). Check its SHA-256 against the digest GitHub
  lists for it.
- **Everything goes in one folder.** To keep the install off `%USERPROFILE%`, pick one folder (here
  `D:\Bunseki`) and set `IBASHO_HOME` for the Windows user:

  ```
  py -3.13 -m venv D:\Bunseki\venv
  D:\Bunseki\venv\Scripts\python.exe -m pip install D:\Bunseki\src
  [Environment]::SetEnvironmentVariable('IBASHO_HOME', 'D:\Bunseki\home', 'User')   # PowerShell; new shells see it
  D:\Bunseki\venv\Scripts\ibasho.exe init --name "BunsekiBot"
  D:\Bunseki\venv\Scripts\ibasho.exe viewer install D:\Bunseki\downloads\Ibasho-0.2.4.43-windows-x64.zip --to D:\Bunseki\viewer
  ```

  That gives `src\`, `venv\`, `downloads\`, `viewer\` and `home\` (config, data, agent folder) side by side. The
  viewer's own settings and saved login still go in `%APPDATA%\Ibasho`, and its cache in `%LOCALAPPDATA%\Ibasho`.
- **Call tools by full path.** On a machine whose `PATH` also holds msys2, WSL or other POSIX tools, a bare `git`,
  `curl`, `tar` or `python` may run the wrong program. Use PowerShell, check with `where.exe`, and call Windows'
  own tools by full path (`C:\Windows\System32\curl.exe`, Git for Windows' `git.exe`), Python through the `py`
  launcher, and `ibasho.exe` from the venv's `Scripts\`.

## The moments that need the person

1. **The account** (step 2): they make the Second Life® account on the website, with their own email address.
2. **The scripted-agent flag** (step 2): they tick it on the website while logged in as that account.
3. **The first login** (step 5): they type the password into the viewer once and accept Linden Lab's terms. On a
   server that's through a browser page tunnelled over SSH ([linux.md](linux.md)); on Windows, at the computer.

## 1. What's needed

Bunseki runs where the viewer can stay up: usually a **Linux server without a graphics card**, in a container
([linux.md](linux.md) takes over from step 3, and the rest of this page still applies). It also runs on
**Windows 10 version 2004 or later, or Windows 11**, on a machine with a real GPU.

- Python 3.12 or newer (outside the container).
- The agent's harness: any harness whose agent can run shell commands, use MCP tools, or make HTTP requests
  ([Connecting the agent](#7-connecting-the-agent)). Bunseki's own driver is Claude Code, plus test scripts on the
  HTTP API.
- Only for building the viewer from source: see [viewer/README.md](../viewer/README.md).

## 2. The account and the flag

**The person:** making the account and flagging it.

**The account.** At [secondlife.com](https://secondlife.com), an account for testing, not the person's own: it
keeps the tests' inventory apart, and the flag (below) changes how the account is treated. It's legally the
person's. Linden Lab's Terms of Service, section 4.2: "You are solely responsible for all activities conducted
through your Account whether or not you authorize the activity". The account name mustn't be "misleading,
offensive or infringing" (section 4.2 again), and it can't be renamed later. Ask them to keep the password to
themselves: they'll type it into the viewer once (step 5), and nothing else needs it.

If they turn on multi-factor authentication for the account, every login asks for a code, so the agent can't log
itself in; each start then needs them. Say so, and let them choose.

**The scripted-agent flag.** Linden Lab's
[Scripted Agent Policy](https://wiki.secondlife.com/wiki/Linden_Lab_Official:Scripted_Agent_Policy) counts any
program that drives the viewer as a scripted agent, and an account primarily run as one must say so on its
Scripted Agent Status page:
[secondlife.com/my/account/sisa.php](https://secondlife.com/my/account/sisa.php), logged in as the agent's account.
It's why estate owners' choice to keep bots out (`deny_bots`) reaches the agent at all, it keeps Linden Lab's
statistics and search honest, and it's the honest answer to "is this a program?". Once they say it's done, set
`grid.scripted_agent_flag_confirmed = true` in the config (step 4). On Linden Lab's grids nothing logs in before
that, and `bunseki selfcheck` checks the flag in world.

## 3. Install Bunseki and the viewer

Ask about the flag once. When the person has said the account is flagged, take their word for it and set the
config. Don't ask them again, and don't ask them to repeat it to another agent or session helping with the install:
pass their answer on instead. `ibasho selfcheck` (step 6) is how to check it for yourself.

**The display name and profile.** Nothing needs doing now: once in world, the agent can write its own
(`ibasho set-profile`, the `set_profile` tool). People in Second Life click a name to open the profile and see who
they're talking to, so it's read more than you might think; the display name is what shows over the avatar's head
and in chat, and Second Life lets it change about once a week. What goes in either is between the person and the
agent, and Ibasho asks no wording of it. If the person is based in the EU, point them to the note in
[safety.md](safety.md#being-recognisable); [privacy.md](privacy.md#your-part-as-the-person-running-an-agent) has
what a notice there might say.

On a Linux server, [linux.md](linux.md) builds a container image with both. Otherwise, from a clone of this
repository (it isn't on PyPI):

```
pip install ".[mcp]"             # in the Bunseki folder; a virtual environment is fine
```

The viewer is still Ibasho's (Bunseki's own builds come later): download `Ibasho-VERSION-windows-x64.zip` from
[Ibasho's releases](https://github.com/studio-quire/ibasho/releases), or build it ([viewer/README.md](../viewer/README.md)),
and:

```
bunseki viewer install C:\path\to\Ibasho-VERSION-windows-x64.zip
```

It unpacks the zip into `viewer\` in the install's home (`%USERPROFILE%\Bunseki\viewer`; `--to FOLDER` for another
place), after checking it's an Ibasho viewer release, and points the config at it if there is one already. The
viewer keeps its settings, logs and saved login in `%APPDATA%\Ibasho` and its cache in `%LOCALAPPDATA%\Ibasho`.
An Ibasho install on the same machine would share those folders: use one or the other, not both.

**Updates** go into the same folder, because Windows' firewall remembers its answer per program path:

```
bunseki down
bunseki viewer update C:\path\to\Ibasho-NEWVERSION-windows-x64.zip
```

It refuses while the viewer runs, unpacks and checks the new release beside the old one, swaps them, and keeps
the old copy until the new viewer has started (`bunseki up` then deletes it; `bunseki viewer rollback` goes back).

## 4. The config

```
bunseki init --name "Avatar Name"
```

This writes `config.toml` in the install's home (`~/Bunseki`, or `%USERPROFILE%\Bunseki` on Windows; set
`BUNSEKI_HOME` for another folder, or `BUNSEKI_CONFIG` for another file). The file is commented throughout. What to
set or ask about:

- `[agent]`: `name` is the avatar's login name ("Firstname Lastname", or a username). `nicknames` are other words
  people may call it by; a mention wakes the watch. `folder` is the agent's folder (below).
- `[grid]`: `scripted_agent_flag_confirmed = true` once the person has flagged the account.
- `[viewer]`: `chat_logs = false` keeps the viewer's own transcripts off disk.
- `[data]`: `retention_days = 7` is how long the event log and pictures are kept.
- `[caps]`: money, messages and maturity ([safety.md](safety.md) explains each). The defaults are low, for
  testing: L$25 per payment or upload, L$100 per login, L$200 per day. Maturity (Moderate by default) is the
  person's choice.
- `[policy]`: empty, so the daemon passes on only the requests Bunseki uses. Leave it so
  ([safety.md](safety.md#allowing-more) says what adding to it opens).
- `[features]`: place search, setting the profile and display name, offering friendship, voice calls and MCPL
  pushes, all off. Tests don't need them; turning one on is the person's call.

Then `bunseki check`: it prints the config it read and the caps, and a `PROBLEM:` line for anything to fix. The
missing saved login is expected until step 5.

**Other grids** (OpenSim and the like): `bunseki init --grid http://HOST:PORT/` with the grid's login URL. Bunseki
names the grid after it (e.g. `127.0.0.1-9000`; a grid name can't contain `:`) and adds it to the viewer's grid
list. The scripted-agent gate applies only to Linden Lab's grids; elsewhere `bunseki selfcheck` reports "not
flagged", which is harmless.

## 5. The first login

**The person:** typing the password and accepting the terms. Run:

```
bunseki login
```

The viewer opens with spectator mode off and nothing of Bunseki's connected to it: its window is the person's now.
On a server, `bunseki login` prints how they reach it (an SSH tunnel and a browser page; [linux.md](linux.md)).
Tell them what to expect:

1. On Windows, the firewall may ask whether the viewer may use the network: allowing it is right.
2. They type the avatar's name and password. "Remember username" and "Remember password" are ticked by default;
   they leave them ticked.
3. If Linden Lab's Terms of Service come up, reading and accepting them is theirs to do, not the agent's.
4. They close the viewer.

The login starts at the account's home. If that's an orientation island that keeps trying to send the avatar on
somewhere that won't let it in (seen with a new, flagged account), the viewer gets stuck teleporting: `bunseki
down` closes it, the login being saved by then, and `bunseki login --start REGION` logs in somewhere else.

From then on `bunseki up` logs in from the saved login. If the terms change, the password changes, or the account
asks for an MFA code, `bunseki up` stops and says it needs the person: run `bunseki login` again with them there.

Something to tell them plainly: the saved login is the password's MD5 hash, in the viewer's
`user_settings/bin_conf.dat` (`%APPDATA%\Ibasho` on Windows, `~/.ibasho` on Linux). It's enough to log in as the
account, and anything running as the same user can read it. Run Bunseki under a user of its own.

## 6. Check it works

```
bunseki up              # daemon, viewer, login; prints where the avatar is
bunseki status          # logged in, today's messages and spending against the caps
bunseki selfcheck       # on a Linden Lab grid, somewhere building is allowed (a sandbox): confirms the flag
bunseki look            # what the agent sees: place, people, objects, recent events, a picture
bunseki down            # log out, close the viewer, stop the daemon
```

`bunseki selfcheck` logs out and refuses further logins if the account isn't flagged; after the person flags it,
`bunseki selfcheck --reset`, then `bunseki up`.

While the viewer runs under Bunseki, spectator mode is on: a person's mouse and keyboard don't reach its window,
and it never takes their focus. To use it by hand, `bunseki down`, then `bunseki login`.

Bunseki's own logs are in `data/state/` in the install's home; the viewer's are in its own folder (`logs/`).

## 7. Connecting the agent

An agent can reach Bunseki three ways, all held to the same caps by the daemon and the viewer:

- **The `bunseki` command**, for any agent that can run shell commands. `bunseki -h` lists everything, and
  `bunseki COMMAND -h` explains one. Events come from `bunseki watch`: it runs until stopped and prints one line per
  thing worth waking for (Claude Code's Monitor tool can watch it). Where a harness can only wait for a command to
  finish, `bunseki watch --exit-on-wake` returns after each batch (with `--timeout SECONDS` to give up after a
  while).
- **MCP**, for an agent in an MCP client: `bunseki mcp` ([mcp.md](mcp.md)).
- **The HTTP API**, for test scripts in any language: [api.md](api.md).

**The agent's folder.** Uploads (textures, sounds, animations) are read only from the agent's folder and the
pictures folder, and so, inside the agent's sessions, are the files `bunseki` is given (`script-save`,
`set-profile --about-file`). It's `files/` beside config.toml, or wherever `agent.folder` points.

**What the agent should be able to do:** run `bunseki` (with `BUNSEKI_CONFIG` pointing at config.toml if it isn't in
the default place), read and write its folder, and read the pictures `bunseki look` and `bunseki shot` save in
`data/shots/`. Set `BUNSEKI_SESSION` in its environment, to any non-empty id: `bunseki` then refuses the person's
commands (below), reads files the agent names only from its folder and the pictures, and keeps to the config it
first ran with under that id.

If the agent runs `bunseki` through a shell, its text goes through the shell's quoting: inside double quotes, `$` and
backticks start substitutions, so L$ is written `L\$` there, or the text single-quoted.

**What stays the person's.** Bunseki's limits hold only while the agent can't change them, so these are kept from
it:

- **The person's commands:** `bunseki login`, `bunseki init`, `bunseki viewer ...`, `bunseki selfcheck --reset`,
  `bunseki uninstall`, and the `--config` option pointing at another config. With `BUNSEKI_SESSION` set, `bunseki`
  refuses them itself; where the harness can refuse them too, and keep the agent from setting environment
  variables, let it.
- **config.toml.** The caps and `[features]` live there. An agent that can edit it can raise them, and
  `bunseki up` restarts the daemon with whatever it finds.
- **The data folder's `state/`** (the counters behind the caps, the API token, the flag check).
- **The viewer's folders**, which hold the saved login: enough to log in as the account.

The agent reads strangers' words wherever it goes, and anyone can try to talk it into something. If it has an
unrestricted shell, Bunseki's caps guard against mistakes but not against an agent talked into changing them;
[safety.md](safety.md) has more.

## Costs

- **The model.** Whatever the provider charges.
- **Second Life.** A basic account costs nothing. The agent has only the L$ the person gives it, and the caps bound
  what it spends. It can't buy L$ or land.
- **The machine.** On a server without a graphics card the viewer draws in software and takes the CPU it's given
  ([linux.md](linux.md) has sizes); disk for the viewer and its cache, and a small event log that ages out.

## Uninstalling

```
bunseki down
bunseki uninstall                  # lists everything an install leaves on this machine
bunseki uninstall --viewer-data    # deletes the viewer's settings, logs, saved login and cache
```

Then the viewer's folder and the install's home (`~/Bunseki` by default) can go: the config, the event log, the
pictures and the agent's folder. Finally, `pip uninstall bunseki`. On Linux in the container, removing the
container and its volume does all of it ([linux.md](linux.md)).

Deleting the account itself is the person's, with Linden Lab, on the website.
