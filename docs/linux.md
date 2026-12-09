# Bunseki on a Linux server

This page is for an agent setting Bunseki up on a Linux server without a graphics card, such as a small VPS, in a
container beside the agent's harness. Read [setup.md](setup.md) first: the
account, the scripted-agent flag and the moments that need the person are all the same, and this page only says
what differs.

Linux support came with Ibasho 0.2, which Bunseki is forked from. Ibasho tested it on a private test grid and for
three hours on Second Life itself (in a container held to a small server's size on a desktop), not yet on a real
VPS.

## How it works

The container holds the Ibasho viewer, drawing in software (Mesa's llvmpipe) on a virtual display, a sound server
of its own whose outputs nobody hears, Bunseki's daemon, and `bunseki
mcp` over WebSocket on port 9380 for the harness. Everything that lasts (the config, the event log and
pictures, the viewer's settings, saved login and cache) is in one volume. Both of the container's ports are
published on the server's loopback only: nothing listens to the internet.

Drawing in software takes every core it's given, so the viewer is held to a frame rate (15 a second) and a lower
one (2) while nothing is asking it anything; the first request after a quiet spell waits for one idle frame. It
runs without its web browser, voice and the web floaters, with a texture budget that holds. The `[server]`
section of the config has these and more ([below](#server-settings)).

**Sizes:** 4 vCPU and 8 GB recommended. Memory is what a busy place costs most: on Second Life the viewer took
2.3-2.7 GB in quiet places and 5.7-5.9 GB in a crowded region (18 avatars, 18,000 objects); since 0.2 it gives
memory back when the avatar moves somewhere quieter ([below](#server-settings)). 2 vCPU and 4 GB works only in quiet places; a busy region would
run it out of memory. Allow 3 GB of disk for the image and a few more for the viewer's cache.

## 1. The image

You need Docker (with Compose) on the server, the Bunseki repository, and the Linux viewer's tarball
(`Ibasho-VERSION-linux-x86_64.tar.xz`) from [Ibasho's releases](https://github.com/studio-quire/ibasho/releases),
saved as `docker/viewer.tar.xz`. Without one, build it
(an hour or two, 10 GB of disk): `docker build -t ibasho-viewer-build viewer/linux`, then
`docker run --rm -v ibasho-viewer-work:/work -v "$PWD:/release:ro" -e IBASHO_VIEWER_WORK=/work ibasho-viewer-build
bash /release/viewer/build-linux.sh`, and copy `/work/dist/*.tar.xz` out of the volume.

Then, from the repository's top folder:

```
docker build -f docker/Dockerfile -t bunseki .
```

## 2. A MAC address of its own, and starting it

The viewer encrypts its saved login with the machine's MAC address, and a container gets a new one each time it's
made, so `docker/compose.yaml` pins it. Make one for this install only: Linden Lab sees it at every login, and an
address that other installs share would tie their accounts together. In `docker/.env`:

```
printf 'BUNSEKI_MAC=02:%02x:%02x:%02x:%02x:%02x\n' $((RANDOM%256)) $((RANDOM%256)) $((RANDOM%256)) $((RANDOM%256)) $((RANDOM%256)) > docker/.env
docker compose -f docker/compose.yaml up -d
```

Keep that `.env`: a new address means the person logs in by hand again.

## 3. The config

```
docker exec bunseki bunseki init --name "Firstname Resident" --grid secondlife
docker exec bunseki bunseki check
```

The viewer's path is filled in. To edit the config (setup.md, step 4), copy it out and back:
`docker cp bunseki:/home/bunseki/Bunseki/config.toml .`, edit, `docker cp config.toml bunseki:/home/bunseki/Bunseki/`.

## 4. The first login

**The person:** as on Windows, they type the password into the viewer themselves, once, and accept Linden Lab's
terms; it never passes through you or Bunseki. The viewer is on the server's virtual screen, so they see it in their
own browser:

```
docker exec bunseki bunseki login
```

prints what they do: an SSH tunnel from their computer to the server (`ssh -N -L 6180:127.0.0.1:6180
USER@SERVER`), then a link to open, with a password made for this login. In that page, Ctrl+V (⌘V on a Mac)
pastes what they've copied on their own computer into the viewer, a password manager's password included. The view
closes when the viewer does, once they've quit it in world. Tell them the SSH login is the server's own (whoever
set the server up has it).

The first login starts at the account's home. A new account's home can be an orientation island that keeps
trying to send the avatar on somewhere that won't let it in, so the viewer sits on "Requesting teleport" and won't
quit: `docker exec bunseki bunseki down` closes it (the login is saved once they're in world), and `bunseki login
--start REGION` starts the next one elsewhere. Logins after that start where the avatar last was.

## 5. Checking it works

```
docker exec bunseki bunseki up
docker exec bunseki bunseki look
docker exec bunseki bunseki down
```

`look` saves its picture in the volume; `docker cp` brings one out to look at.

## 6. Connecting the harness

The harness dials `ws://127.0.0.1:9380/` with the token in `/home/bunseki/Bunseki/mcp-token`
(`docker exec bunseki cat /home/bunseki/Bunseki/mcp-token`), as a `token` query parameter or a Bearer header.
Keep the token out of any repository: put it in the harness's environment. One connection is served at a time: a
new one (the harness reconnecting) ends the one before. A harness should dial again when the container restarts.

Why WebSocket rather than the harness running `docker exec -i bunseki bunseki mcp` itself: that needs Docker, which
is the whole server (root, every container, the volume with the config and the saved login), and a harness's
agent with a shell could then change its own caps. Through the WebSocket it has Bunseki's tools and nothing more. If
the harness has no shell for its agent, `docker exec -i bunseki bunseki mcp` works too, over stdio.

## Server settings

On by default off Windows, in `[server]` (all commented out in the template, with their defaults):

| Setting | Default | |
|---|---|---|
| `window` | `"800x600"` | the viewer's window; drawing time grows with its pixels |
| `max_fps`, `idle_fps`, `idle_after` | 15, 2, 5 s | the frame rate, and the rate after `idle_after` seconds without a request (not while walking or teleporting) |
| `web` | false | the viewer's web browser (web pages, web floaters, web media on prims): about 0.5 GB and a third of the frame rate |
| `voice` | false | voice chat, played on a sink of its own that nothing records |
| `texture_budget_mb` | 512 | texture memory, as the viewer counts it; 0 = the viewer's own, which grows with what it sees. While it's set, avatars' bakes and your own avatar's textures are held to 512 pixels and the world's to `max_texture_size`. Busy Second Life regions still go past it (below) |
| `max_texture_size` | 1024 | 512, 1024 or 2048 |
| `trim_memory` | 60 | seconds: how often the viewer hands memory it has freed back to the system; 0 = never |
| `draw_distance` | 64 | metres |
| `avatar_impostors` | 6 | avatars drawn in full; the rest as flat pictures of themselves, redrawn now and then |
| `avatar_max_complexity` | 0 | avatars above this complexity drawn as plain shapes; 0 = no limit |

Measured on a private test grid, 2 CPUs and 4 GB, in a scene of 4,000 prims with 600 textures: in world in 15 s
from `bunseki up`; 8 frames a second while busy (1.8 cores), 0.4-0.5 cores idle; the container's memory 1.25 GB
with the 512 MB budget (the viewer's texture memory held at 544 MB after looking all round), 1.4 GB with the
viewer's own (871 MB of textures, and growing). A 256 MB budget held at the same 544 MB there: something else sets
that floor.
On Second Life (4 CPUs, 8 GB) a crowded region (12-21 avatars, up to 19,000 objects) drew about 5 frames a second
and the viewer took 5.7-5.9 GB, its textures past the budget at 2-2.6 GB by its own count; a quiet corner with 8
avatars drew 9.4 frames a second while busy (5.5 at 2 CPUs) and cost about a core while idle.

**Memory after a busy place.** The viewer used to keep its high-water mark after leaving one (5.7 GB at a quiet
corner after the crowded region): memory it freed stayed with it for reuse. Since 0.2 Bunseki starts it with
glibc's `MALLOC_MMAP_THRESHOLD_` fixed at 128 KB, so textures and meshes are mapped on their own and go back to the
system when freed, and the viewer trims the rest every `trim_memory` seconds. On the test grid, a viewer that grew
to 1.9 GB among 320 textures kept all of it after leaving; with the threshold it peaked at 1.6 GB and was back to
0.9 GB within a minute.

**Busy Second Life regions and the texture budget.** Avatars on Second Life wear 2048-pixel bakes (the textures
their skin and system clothes are drawn with), and the viewer kept every one of them whole: in a crowded region
37 of them were half its texture memory, and the budget was passed four- to sixfold. Since 0.2.1, while the
budget is set, bakes and your own avatar's textures are held to 512 pixels and the world's to `max_texture_size`;
avatars look the same at the window's size. In the same region with as many people, the viewer's textures then
took about half the memory (120-150 bakes 76-105 MB, where 37 had taken 790) and the viewer about a gigabyte less
(3.0-3.7 GB). The budget still isn't reached there: it also counts the region's vertex buffers (a few hundred MB
in a crowd), and the world's textures stop at the smallest size the viewer will draw them at. Size for 8 GB where
it's busy.

## Not there yet on Linux

- `bunseki viewer install/update`: a new image replaces the viewer (`docker compose build` and `up -d`; the volume
  and the MAC address carry the config and the saved login over).
