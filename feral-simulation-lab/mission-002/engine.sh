#!/usr/bin/env bash
set -euo pipefail

mission=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname -- "$mission")
engine="$root/.engine"
if [[ ! -x "$engine/go/bin/go" ]]; then
    "$root/scripts/setup.sh"
fi
repository="$engine/forever"
source="$engine/mission-002"
commit=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["engine_commit"])' "$mission/ENGINE_LOCK.json")
git -C "$repository" fetch --no-tags --depth=100 origin "$commit"
if [[ ! -e "$source/.git" ]]; then
    git -C "$repository" worktree add --detach "$source" "$commit"
fi
[[ $(git -C "$source" rev-parse HEAD) == "$commit" && -z $(git -C "$source" status --porcelain) ]]
export PATH="$engine/go/bin:$engine/protoc/bin:$engine/bin:$PATH"
export GOBIN="$engine/bin" GOCACHE="$engine/cache" GOMODCACHE="$engine/modules" GOPATH="$engine/gopath" GOTOOLCHAIN=local
cd "$source"
make sim/core/proto/api.pb.go
CGO_ENABLED=0 GOAMD64=v2 go build -mod=readonly -p 2 -tags=with_db -ldflags "-s -w -X main.Version=mission-002-$commit" -o "$engine/bin/wowsimcli-m002" ./cmd/wowsimcli
go version -m "$engine/bin/wowsimcli-m002"
