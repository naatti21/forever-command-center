# FCC Anywhere security review

- The HTTP listener is loopback-only. Remote configuration requires an exact .ts.net host, authenticated HTTPS forwarding and one authorized Tailscale login. Tailscale Serve strips untrusted identity headers. Other software already running locally is inside the trusted desktop boundary. [Tailscale Serve identity](https://tailscale.com/docs/features/tailscale-serve#identity-headers)
- Writes require the exact Origin, a same-origin custom header, JSON and a bounded explicit length. Cross-origin, anonymous, wrong-user and oversized requests were tested. There are no CORS allowances or HTTP backup/restore commands.
- The remote interface blocks local browser-data migration and the legacy control endpoints. It exposes normalized FCC observation fields and allowlisted research assets. Raw WoW account files, private local paths, and SQLite files remain off HTTP.
- The service worker bypasses private API requests. IndexedDB retains offline snapshots and drafts on the authorized device. Clearing access in the tailnet does not erase the existing offline copy. Clear the app's site data when retiring a device.
- Browser content uses text rendering. Lua decodes a bounded non-executable packet, verifies character identity and checksum and escapes WoW markup in manual text.
- The installer takes backups and refuses an addon install with a running WoW process. It leaves public connectivity and optional startup disabled unless the user performs the documented setup.
- A real Windows Tailnet and second device were unavailable. Verify private scope and test the actual device before relying on remote use.

The reviewed Serve reverse proxy preserves the request host for its default forwarding mode and supplies X-Forwarded-Proto for HTTPS. The FCC procedure uses this default mode. Proxy behavior on the installed Windows version remains an acceptance check. [Tailscale Serve source](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go)
