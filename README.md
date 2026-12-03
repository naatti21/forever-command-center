# Forever Command Center · Connected Intelligence

Käynnistä Windowsissa start-fcc.cmd. Muilla alustoilla käytä komentoa python -m local_bridge --open. Pelitön tutkimustila käynnistyy valitsimella --research-only. Connected-näkymä on reitillä /connected.

[Asennus](INTEGRATION_GUIDE.md) · [Addon ZIP](dist/FCC-Addon-0.1.2.zip) · [Testit](TEST_REPORT.md) · [Checkpointit](BUILD_PROGRESS.md)

## Aiemman Bridge- ja alt-näkymän käyttö

# Forever Command Center
An independent World of Warcraft: Forever addon and local alt dashboard learning project.

**Status: v0.2 local bridge development candidate, with addon v0.1.1.** See the [addon smoke test](docs/SMOKE-TEST.md) for client verification.

The addon stores read-only character snapshots in FCCDB. Forever characters are identified by their complete two-part name. The optional Python bridge reads that file and serves JSON over loopback.

## Run the local bridge on Windows

Double-click `start-bridge.cmd` from the extracted or cloned repository. Check the URL printed in the console at `/health`. The current snapshot is available at `/api/snapshot`. WoW writes the source file on logout or `/reload`.

The bridge uses Python 3.10+ and the standard library. See [local bridge setup, options and API](docs/LOCAL-BRIDGE.md).

## Try the development addon
- Download this development branch as a ZIP and extract it.
- Copy `addon/ForeverCommandCenter` into `World of Warcraft/_forever_/Interface/AddOns/`.
- Log in, run `/fcc` and `/fcc debug`, then `/reload`.
- Follow [the client smoke test](docs/SMOKE-TEST.md).
- Never commit actual SavedVariables to this public repository.

## Development
Run `lua5.1 tests/addon_spec.lua` and `python -m unittest discover -s tests -p "test_*.py"` from the repository root.
See [APP-SPEC](APP-SPEC.md) and [changelog](CHANGELOG.md).
