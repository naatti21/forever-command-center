#!/usr/bin/env bash
set -euo pipefail
mission=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname -- "$mission")
engine="$root/.engine"
rev=6d9f826e21a1a0f5b0a93c79e26f63917aa77cf9
if [[ ! -x "$engine/go/bin/go" ]]; then "$root/scripts/setup.sh"; fi
if [[ ! -e "$engine/mission-005/.git" ]]; then
    git -C "$engine/forever" fetch --no-tags --depth=100 origin "$rev"
    git -C "$engine/forever" worktree add --detach "$engine/mission-005" "$rev"
fi
cd "$engine/mission-005"
[[ $(git rev-parse HEAD) == "$rev" && -z $(git status --porcelain) ]]
export PATH="$engine/go/bin:$engine/protoc/bin:$engine/bin:$PATH"
export GOBIN="$engine/bin" GOCACHE="$engine/cache" GOMODCACHE="$engine/modules" GOPATH="$engine/gopath" GOTOOLCHAIN=local
make sim/core/proto/api.pb.go
CGO_ENABLED=0 GOAMD64=v2 go build -mod=readonly -p 2 -tags=with_db -ldflags "-s -w -X main.Version=mission-005-$rev" -o "$engine/bin/wowsimcli-m005" ./cmd/wowsimcli
go version -m "$engine/bin/wowsimcli-m005"
