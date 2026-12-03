#!/usr/bin/env bash
set -euo pipefail
mission=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname -- "$mission")
engine="$root/.engine"
rev=6d9f826e21a1a0f5b0a93c79e26f63917aa77cf9
tree=mission-005
binary=wowsimcli-m005
if [[ ${1:-} == --patch-probe ]]; then
    rev=01e22f0426aac6e22129f51adddccb387716f222
    tree=m005-review
    binary=m005-review
fi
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
if [[ "$tree" == m005-review ]]; then
    CGO_ENABLED=0 GOAMD64=v2 go build -p 2 -tags=with_db -o "$engine/bin/$binary" ./cmd/wowsimcli
    exit
fi
CGO_ENABLED=0 GOAMD64=v2 go build -mod=readonly -p 2 -tags=with_db -ldflags "-s -w -X main.Version=mission-005-$rev" -o "$engine/bin/$binary" ./cmd/wowsimcli
go version -m "$engine/bin/$binary"
