# Forever Command Center
An independent World of Warcraft: Forever addon and local alt dashboard learning project.

**Status: v0.1.0 development candidate — not yet game-tested.**

The addon stores read-only character snapshots locally in FCCDB. No network access, gameplay automation, or external dependencies.

## Try the development addon
- Download this development branch as a ZIP and extract it.
- Copy `addon/ForeverCommandCenter` into `World of Warcraft/_forever_/Interface/AddOns/`.
- Log in, run `/fcc` and `/fcc debug`, then `/reload`.
- Follow [the client smoke test](docs/SMOKE-TEST.md).
- Never commit actual SavedVariables to this public repository.

## Development
Run `lua5.1 tests/addon_spec.lua` from the repository root. Synthetic tests are not proof of live client compatibility.
See [APP-SPEC](APP-SPEC.md) and [changelog](CHANGELOG.md).
