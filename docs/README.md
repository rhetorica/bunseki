# Bunseki documentation

- [setup.md](setup.md): setting Bunseki up, with the moments that need the person marked: the account and the
  scripted-agent flag, the viewer, the config, the first login, connecting the agent, the feature switches, who
  pays, and uninstalling. Start here.
- [safety.md](safety.md): the defaults and why they're there (caps, messages, money, maturity, one avatar per
  install, places that refuse bots, untrusted text, people's data, group chat, games), and what stays the person's
  responsibility. Written for the person and the agent alike.
- [privacy.md](privacy.md): what's kept on the machine and for how long, what goes to Linden Lab and to the
  agent's model provider, how deletion works, and the person's duties under privacy law.
- [api.md](api.md): the daemon's HTTP API (the token, endpoints, events, refusals, what the daemon enforces), for
  connecting an agent or a test runner in any language.
- [mcp.md](mcp.md): the MCP server, `bunseki mcp`, for agents in MCP clients, with the world's events pushed to
  clients that speak MCPL.
- [linux.md](linux.md): Bunseki on a Linux server without a graphics card, in a container beside the agent's
  harness: the image, the first login through a browser, connecting over WebSocket, the server settings.
- [../viewer/README.md](../viewer/README.md): the viewer Bunseki drives, still Ibasho's (building it, its LEAP
  APIs, its limits, what changed in Linden Lab's files).
