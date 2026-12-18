# SECURITY.md: review rules

The full design review is in `docs/history/SECURITY_REVIEW.md`. Reviewers: flag any of these as P1.

- **Loopback only.** The bridge listens on `127.0.0.1`. Do not bind other interfaces or add CORS allowances. Remote use goes only through the documented Tailscale Serve setup with an exact `.ts.net` host and one authorized login.
- **Writes are guarded.** Write endpoints require the exact Origin, the same-origin custom header, JSON and a bounded explicit length. Any new endpoint must keep these checks and have a test for cross-origin, oversized and anonymous requests.
- **No private data over HTTP or in the repo.** Raw WoW account files, SavedVariables, SQLite files, local paths, account names and tokens stay off HTTP and out of commits, logs, fixtures and screenshots.
- **No code execution from data.** Data from SavedVariables, the engine or the network is rendered as text (`textContent`), never put into `innerHTML` unescaped. The addon decodes only bounded, non-executable packets (no `loadstring` on imported text), checks character identity and checksum, and escapes WoW markup in manual text.
- **Downloads and processes.** Engine downloads come only from `github.com/wowsims/forever` releases over HTTPS. App self-updates (`local_bridge/updater.py`) come only from this repository's own GitHub releases over HTTPS, are checked against the release's `SHA256SUMS.txt` before unpacking, and reject archive entries outside `FCC-<version>/`. Subprocess calls use argument lists, never `shell=True` with user text. The installer refuses to replace addons while WoW is running and takes a backup first.
- **Workflows.** GitHub Actions keep least-privilege `permissions:`; no secrets in logs; no `pull_request_target` running untrusted code.
