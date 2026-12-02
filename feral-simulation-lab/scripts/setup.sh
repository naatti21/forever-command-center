#!/usr/bin/env bash
set -euo pipefail

lab=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
engine="$lab/.engine"
lock="$lab/ENGINE_LOCK.json"

read_lock() {
    python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$lock" "$1"
}

download() {
    local url="$1" file="$2" hash="$3"
    if [[ ! -f "$file" ]]; then
        curl --fail --silent --show-error --location --retry 2 -o "$file.part" "$url"
        printf '%s  %s\n' "$hash" "$file.part" | sha256sum --check
        mv -- "$file.part" "$file"
    fi
    printf '%s  %s\n' "$hash" "$file" | sha256sum --check
}

if [[ $(uname -s)-$(uname -m) != Linux-x86_64 ]]; then
    echo "Setup on lukittu Linux amd64 -työkaluihin." >&2
    exit 1
fi

mkdir -p "$engine"/{bin,protoc,release}
cd "$engine"
repo=$(read_lock repository)
release=$(read_lock release)
commit=$(read_lock engine_commit)
go_ver=$(read_lock go)
protoc_ver=$(read_lock protoc)
plugin_ver=$(read_lock protoc_gen_go)

if [[ ! -d forever/.git ]]; then
    git clone --depth 1 --branch "$release" "$repo" forever
fi
if [[ $(git -C forever rev-parse HEAD) != "$commit" || -n $(git -C forever status --porcelain) ]]; then
    echo "Upstream-checkoutin sisältö poikkeaa lukosta." >&2
    exit 1
fi
python3 - "$lock" <<'PY'
import hashlib, json, pathlib, sys
lock = json.load(open(sys.argv[1]))
for name, expected in lock["pinned_file_sha256"].items():
    with (pathlib.Path("forever") / name).open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != expected:
            sys.exit(f"Tiedosto poikkeaa lukosta ({name})")
PY

download "https://go.dev/dl/go$go_ver.linux-amd64.tar.gz" "go$go_ver.tar.gz" "$(read_lock go_linux_amd64_sha256)"
download "https://github.com/protocolbuffers/protobuf/releases/download/v$protoc_ver/protoc-$protoc_ver-linux-x86_64.zip" protoc.zip "$(read_lock protoc_linux_amd64_sha256)"
download "https://github.com/wowsims/forever/releases/download/$release/wowsimcli_linux_amd64.zip" release.zip "$(read_lock release_linux_amd64_sha256)"
tar -xzf "go$go_ver.tar.gz"
unzip -o -q protoc.zip -d protoc
unzip -o -q release.zip -d release

export PATH="$engine/go/bin:$engine/protoc/bin:$engine/bin:$PATH"
export GOBIN="$engine/bin" GOCACHE="$engine/cache" GOMODCACHE="$engine/modules" GOPATH="$engine/gopath" GOTOOLCHAIN=local
go install "google.golang.org/protobuf/cmd/protoc-gen-go@v$plugin_ver"
cd forever
# The public proxy may redirect this module's ZIP to an unavailable host.
GOPROXY=direct go mod download github.com/cloudflare/circl
make sim/core/proto/api.pb.go
CGO_ENABLED=0 GOAMD64=v2 go build -p 3 -tags=with_db -ldflags "-s -w -X main.Version=$release" -o "$GOBIN/wowsimcli" ./cmd/wowsimcli
go version -m "$GOBIN/wowsimcli"
if [[ ${1:-} == --test ]]; then
    mkdir -p "$lab/reports"
    go test -count=1 -p 3 -tags=with_db ./sim/druid/... ./cmd/wowsimcli/... | tee "$lab/reports/upstream-tests.txt"
fi
