#!/usr/bin/env bash
set -euo pipefail
mission=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname -- "$mission")
engine="$root/.engine"
rev=fe67265b77c8c5ccda0ca425a96d56590222aee1
tree=mission-006
binary=wowsimcli-m006
if [[ ! -x "$engine/go/bin/go" ]]; then "$root/scripts/setup.sh"; fi
if [[ ! -e "$engine/$tree/.git" ]]; then
    git -C "$engine/forever" fetch --no-tags --depth=100 origin "$rev"
    git -C "$engine/forever" worktree add --detach "$engine/$tree" "$rev"
fi
cd "$engine/$tree"
[[ $(git rev-parse HEAD) == "$rev" && -z $(git status --porcelain) ]]
export PATH="$engine/go/bin:$engine/protoc/bin:$engine/bin:$PATH"
export GOBIN="$engine/bin" GOCACHE="$engine/cache" GOMODCACHE="$engine/modules" GOPATH="$engine/gopath" GOTOOLCHAIN=local
make sim/core/proto/api.pb.go
CGO_ENABLED=0 GOAMD64=v2 go build -mod=readonly -p 2 -tags=with_db -ldflags "-s -w -X main.Version=mission-006-$rev" -o "$engine/bin/$binary" ./cmd/wowsimcli
go version -m "$engine/bin/$binary"
