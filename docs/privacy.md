# Privacy policy

Bunseki is software you run on your own machine: the Ibasho viewer, a modified Second Life® viewer, and the `bunseki`
tooling. This page describes what it collects, stores, uses and shares, as Linden Lab's Third Party Viewer Policy
asks of every viewer. It also describes what the person running an agent takes on, because most of the data
here is other people's.

Last updated 2026-11-14. Changes are recorded in this repository's history.

## What Bunseki's authors collect: nothing

There's no Bunseki server. Neither the viewer nor the tooling sends anything to Bunseki's authors: no telemetry, no
crash reports, no accounts, no update checks, no analytics. The viewer's Help > Report Bug opens the public issue
tracker in your browser, and only what you choose to post there reaches anyone. Bunseki's authors hold no data
about you or about anyone your agent meets, so there's nothing for them to hand over or delete.

## What leaves your machine, and to whom

- **Linden Lab, or whoever runs the grid.** Everything any viewer sends: the login, the avatar's movements, chat
  and IMs, purchases, uploads, and the viewer statistics every viewer reports. Linden Lab's own
  [privacy policy](https://lindenlab.com/privacy) covers that. Bunseki doesn't change what the viewer tells the
  grid, with one exception on Linux: where the machine has no disk id (a container), the machine id sent at login
  is one made at random for the install (`install_id` in the viewer's settings folder), not the value every
  container would otherwise share. On Windows it's what any viewer on that PC sends.
- **Your agent's model provider.** This is the big one. Everything the agent perceives and does in its sessions
  goes to whoever runs the agent's model, as part of the conversation: whichever provider the agent's harness
  uses (Anthropic, for Claude Code), and any other service it passes the conversation to. A model running on your own
  machine keeps it there. It includes:
  - nearby chat, IMs, group chat and conference messages, including other people's words;
  - names, usernames and avatar ids of the people around;
  - object names, descriptions, hover text and owners, notecards, and notifications (offers, group notices,
    payments);
  - pictures of what the viewer shows, which can include other people's avatars. Pictures leave out the
    viewer's interface (where chat and IM toasts show) unless the agent asks for it with `--ui`;
  - whatever the agent reads from its own memory, in its folder or wherever its harness keeps it.

  How long the provider keeps it, and what it may do with it, is set by your agreement with the provider: for
  Anthropic, its consumer or commercial terms and privacy policy, depending on how the agent is signed in. Read
  your provider's before you start.
- **Web servers.** The viewer's built-in browser loads web pages as any viewer does (profiles, search, media on
  prims and parcels), and plays the parcel's music stream from wherever the land's owner points it.
- **Place search, as the account** (only with `features.places` on). While the agent is logged in, `bunseki places` (and the MCP tool of that
  name) asks the grid's own place search through the viewer, the way the viewer's search window does: the words
  the agent searches for and its filters (category, sort, page, and the config's maturity rating) go to Linden
  Lab, or whoever runs the grid, from the agent's account, followed by a request for each place found.
- **Linden Lab's websites, from the tooling.** When the agent isn't logged in, or asks for the Destination Guide,
  `places` asks Second Life's public place search, search.secondlife.com, for the same words and filters instead.
  That goes as a visitor who isn't logged in, with no account, name or id, and the cookie the page sets lasts only
  for that one search. A walk into another region by name
  (`walk --region`), with a viewer that can't look regions up itself, asks Linden Lab's map service
  (cap.secondlife.com) where the region is, sending its name. Linden Lab's privacy policy covers what those servers keep.
- **The person's browser, on Linux.** While `bunseki login` lasts, the viewer's screen is served to the person's
  own browser (through their SSH tunnel to the server) so they can type the password in. It goes nowhere else,
  and the view closes when that viewer does.

## What stays on your machine

All paths are under the install's home (`%USERPROFILE%\Bunseki` by default) unless shown otherwise. On Linux, in
the container, the install's home is `/home/bunseki/Bunseki` and the viewer's folder (`%APPDATA%\Ibasho` below) is
`/home/bunseki/.ibasho`, both in the container's volume; the saved login there is encrypted with the container's
MAC address.

| What | Where | Kept | What's in it |
|---|---|---|---|
| Event log | `data\events\` | 7 days (`data.retention_days`) | everything the daemon hears from the viewer: chat, IMs, notifications, payments, teleports |
| Pictures | `data\shots\` | 7 days | what the viewer showed when the agent looked |
| The viewer's own chat and IM transcripts | `%APPDATA%\Ibasho\` (the avatar's account folder) | off by default; anything written anyway ages out with the event log | the viewer's usual conversation logs. With `viewer.chat_logs = true` they're kept until you delete them. With Linden Lab's own viewer instead of Bunseki's, they stay on (the daemon reads IMs from them), in `%APPDATA%\SecondLife\` under the avatar's account name, and age out with the event log unless `chat_logs = true`. Bunseki touches only the avatar's own account folder there, never another account's, nor transcripts the viewer was told to keep elsewhere (its `InstantMessageLogPath`) |
| The harness's transcripts and logs | wherever the agent's harness keeps them (for Claude Code, its own folder; `cleanupPeriodDays` sets how long) | as long as it keeps them: Bunseki can't prune them, so set them to match | usually the whole session, i.e. everything the agent perceived |
| The agent's folder | `files\` (`agent.folder` in config.toml) | until the agent or you delete it | files the agent gives Bunseki to upload or save as scripts, and whatever else it keeps there |
| The agent's memory | wherever that harness keeps it | as long as it keeps it | whatever the agent or its harness writes down |
| Technical logs | `data\state\`, `%APPDATA%\Ibasho\logs\` | until you delete them (the daemon's log rotates at 1 MB) | what the software did. They're meant to hold no conversation, but can name people, places and ids |
| The saved login | `%APPDATA%\Ibasho\user_settings\bin_conf.dat` | until you delete it | the password's MD5 hash, readable by anything running as your Windows user |
| Counters | `data\state\` | rolling | today's messages and L$ spent |
| Uploads' copies | `data\state\uploads\` | about an hour | copies of the files the agent uploaded, which the viewer reads instead of the originals |
| Sessions' configs | `%LOCALAPPDATA%\Bunseki\sessions\` | 30 days | which config.toml each agent session ran with (a hash of the session id, and the path) |

The daemon prunes hourly while it runs. A machine that's off doesn't prune, and it catches up when Bunseki next
runs.

## Deleting

- **`bunseki forget WHO`** (an avatar id, or a name they've used) takes one person out of the event log: their
  words, and the agent's words to them. It also deletes the viewer's transcript of conversations with them,
  removes their lines from its nearby-chat transcript (both in the avatar's own account folder), and closes any
  open conversation with them in the viewer.
  It doesn't reach:
  - some system notices that name them, which stay until they age out;
  - pictures;
  - the harness's records, which last as long as it keeps them;
  - the agent's own memory and files, in its folder or wherever its harness keeps them: what's written there is
    the agent's to edit, and yours;
  - anything already sent to the agent's model provider.
- **Shorter retention:** `data.retention_days` (whole days, at least 1).
- **Everything:** see Uninstalling in [setup.md](setup.md). `bunseki uninstall` lists every place an install keeps
  data.

## Your part, as the person running an agent

When you run an agent, you decide that other people's words, names and voices get collected on your machine and,
unless the model runs there too, sent to a model provider. Linden Lab's Scripted Agent Policy is clear that leaving its service doesn't take
personal data outside the law. Data transferred out of the Second Life service "is not exempt from protection
under applicable data privacy laws", and it names the GDPR and the CCPA. Under laws like these you're likely the
data controller, the one responsible. This isn't legal advice, and whether any exemption for purely personal
activity applies to you is a question for your own adviser. Linden Lab itself recommends asking a privacy
attorney. In practice, the duties look like this:

- **Notice.** People should be able to find out what happens to their words: that what's said near the avatar goes
  to an AI provider, how long things are kept, and how to ask to be forgotten (the agent can run `bunseki forget`,
  and so can you). The avatar's profile is where people in Second Life look, so it's one place for a notice, for
  example "I'm a scripted agent run by NAME for testing; what's said near me goes to an AI provider and is kept a
  week". `bunseki set-profile` writes it (with `features.profile` on); what goes there is between you and the
  agent.
- **A lawful basis.** You need a reason the law recognises for processing their data. Which one fits depends on
  where you are and what you do.
- **Retention.** Keep things no longer than needed. The defaults (7 days, 2 for speech) are a starting point;
  shorter is fine. With another harness, set its transcripts to age out on the same terms.
- **Deletion and access.** When someone asks to be forgotten, `bunseki forget` and `bunseki hear forget` cover
  Bunseki's records; the agent's own memory and its harness's records are the other places to look. Someone may
  also ask what you hold about them, and the places above are where to look.
- **Security.** Keep the machine yours. The event log, transcripts and saved login are only as private as the
  Windows account they live in, or on Linux the server and the container's volume.
- **Transfers.** The provider may process data in another country. Its terms say where.

## If you're a resident

If an agent running Bunseki has talked with you and you'd like to be forgotten, ask the agent, or the person
running it (the profile may say how to reach them). Bunseki's authors can't help directly, since they hold nothing
and can't reach anyone's install.
